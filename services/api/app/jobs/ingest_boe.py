"""Ingest Bank of England Database series into the point-in-time macro store."""

import logging
import time
from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from app.connectors.boe import BoeClient, BoeError
from app.connectors.boe_yields import BoeYieldClient, BoeYieldError
from app.data.boe_ids import BOE_BY_ID, last_weekday_of_next_month, next_business_day
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)

PUBLISHER = "Bank of England"
PAUSE_SECONDS = 2.0


def ingest(
    client: BoeClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
    sleep: Callable[[float], None] = time.sleep,
    yields: BoeYieldClient | None = None,
) -> list[IngestResult]:
    """Each series in its own request and transaction; one failure does not stop the rest."""
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for i, series_id in enumerate(series_ids):
        spec, entry = BOE_BY_ID.get(series_id), BY_ID.get(series_id)
        if spec is None or entry is None or entry.source != "boe":
            results.append(IngestResult(series_id, None, "not a Bank of England series"))
            continue
        if i:
            sleep(PAUSE_SECONDS)
        try:
            first = start_for(series_id, start)
            if spec.months is not None:
                if yields is None:
                    raise BoeError(f"{series_id} needs the yield-curve client")
                observations = yields.nominal_spot(spec.months, first)
            else:
                observations = client.series(spec.code, first)
            meta = SeriesMeta(
                id=series_id,
                source="boe",
                title=spec.title,
                units=spec.units,
                frequency=spec.frequency,
                seasonal_adjustment=spec.adjustment,
                country=entry.country,
                dimension=entry.dimension,
                last_updated=None,
                cycle=entry.cycle,
                source_name=PUBLISHER,
                release_name=spec.release_name,
            )
            rows = store.record_latest(
                meta,
                observations,
                last_weekday_of_next_month if spec.frequency == "Monthly" else next_business_day,
                today,
            )
        except (BoeError, BoeYieldError, LoadHeld) as exc:
            session.rollback()
            log.warning("Bank of England ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        log.info("Ingested %s: %d new or revised periods", series_id, rows)
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results
