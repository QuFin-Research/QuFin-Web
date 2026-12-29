"""Ingest INEGI (Mexico) series into the point-in-time macro store."""

import logging
from collections.abc import Iterable
from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from app.connectors.base import SourceError
from app.connectors.inegi import InegiClient
from app.data.inegi_ids import INEGI, INEGI_BY_ID, INEGI_COUNTRY
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.jobs.older_history import Older, older_from_fred
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)


def ingest(
    client: InegiClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
    older: Older = older_from_fred,
) -> list[IngestResult]:
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        entry, spec = BY_ID.get(series_id), INEGI_BY_ID.get(series_id)
        if entry is None or spec is None:
            results.append(IngestResult(series_id, None, "not an INEGI series"))
            continue
        meta = SeriesMeta(
            id=spec.id,
            source="inegi",
            title=spec.title,
            units=spec.units,
            frequency="Monthly",
            seasonal_adjustment=spec.adjustment,
            country=INEGI_COUNTRY,
            dimension=entry.dimension,
            last_updated=None,
            cycle=entry.cycle,
            source_name=INEGI,
            release_name=spec.release_name,
        )
        first = start_for(series_id, start)
        try:
            observations = older(series_id, first) + client.series(spec.code, first)
            rows = store.record_latest(meta, observations, spec.release, today)
        except (SourceError, LoadHeld) as exc:
            session.rollback()
            log.warning("INEGI ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results
