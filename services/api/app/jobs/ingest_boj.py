"""Ingest the Bank of Japan's own series into the point-in-time macro store."""

import logging
from collections.abc import Iterable
from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from app.connectors.boj import BojClient, BojError
from app.data.boj_ids import BOJ_BY_ID, BOJ_COUNTRY, BOJ_PUBLISHER, boj_release
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)


def ingest(
    client: BojClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
) -> list[IngestResult]:
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        entry, spec = BY_ID.get(series_id), BOJ_BY_ID.get(series_id)
        if entry is None or spec is None:
            results.append(IngestResult(series_id, None, "not a Bank of Japan series"))
            continue
        meta = SeriesMeta(
            id=spec.id,
            source="boj",
            title=spec.title,
            units=spec.units,
            frequency=spec.frequency,
            seasonal_adjustment=spec.adjustment,
            country=BOJ_COUNTRY,
            dimension=entry.dimension,
            last_updated=None,
            cycle=entry.cycle,
            source_name=BOJ_PUBLISHER,
            release_name=spec.release_name,
        )
        try:
            quarterly = spec.frequency == "Quarterly"
            observations = client.series(
                spec.code, start_for(series_id, start), quarterly, db=spec.db
            )
            rows = store.record_latest(meta, observations, boj_release, today)
        except (BojError, LoadHeld) as exc:
            session.rollback()
            log.warning("Bank of Japan ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results
