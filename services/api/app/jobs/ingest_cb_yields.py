"""Ingest government bond yields from the Riksbank and the Bundesbank (`cb_yield_ids.py`)."""

import logging
from collections.abc import Iterable
from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from app.connectors.base import SourceError
from app.connectors.bundesbank import BundesbankClient
from app.connectors.riksbank import RiksbankClient
from app.data.boe_ids import next_business_day
from app.data.cb_yield_ids import CB_YIELD_BY_ID
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)


def ingest(
    client: RiksbankClient | BundesbankClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
) -> list[IngestResult]:
    """Each series in its own request and transaction; one failure does not stop the rest."""
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        spec, entry = CB_YIELD_BY_ID.get(series_id), BY_ID.get(series_id)
        if spec is None or entry is None or spec.source != client.source:
            results.append(IngestResult(series_id, None, f"not a {client.source} series"))
            continue
        try:
            observations = client.series(spec.code, start_for(series_id, start), today)
            meta = SeriesMeta(
                id=series_id,
                source=spec.source,
                title=spec.title,
                units=spec.units,
                frequency=spec.frequency,
                seasonal_adjustment=spec.adjustment,
                country=entry.country,
                dimension=entry.dimension,
                last_updated=None,
                cycle=entry.cycle,
                source_name=spec.publisher,
                release_name=spec.release_name,
            )
            rows = store.record_latest(meta, observations, next_business_day, today)
        except (SourceError, LoadHeld) as exc:
            session.rollback()
            log.warning("%s ingest of %s failed: %s", client.source, series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        log.info("Ingested %s: %d new or revised days", series_id, rows)
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results
