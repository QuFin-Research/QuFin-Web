"""Ingest Bank of Canada yields into the point-in-time macro store."""

import logging
from collections.abc import Iterable
from datetime import UTC, date, datetime
from functools import partial

from sqlalchemy.orm import Session

from app.connectors.boc import BocClient, BocError
from app.connectors.statcan import StatcanClient
from app.data.boc_ids import BOC_BY_ID, BocSeries
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.data.mof_ids import next_business_day
from app.data.statcan_ids import BOC_EARLIER
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)

PUBLISHER = "Bank of Canada"


def release_date(spec: BocSeries, period: date) -> date:
    """Yields are posted the same day and dated the next business day; the monthly index is dated
    after the 9th of the second month on (rule 9: late is safe)."""
    if spec.frequency == "Daily":
        return next_business_day(period)
    month = period.month + 1
    return next_business_day(date(period.year + month // 12, month % 12 + 1, 9))


def ingest(
    client: BocClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
    earlier: StatcanClient | None = None,
) -> list[IngestResult]:
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        spec, entry = BOC_BY_ID.get(series_id), BY_ID.get(series_id)
        if spec is None or entry is None or entry.source != "boc":
            results.append(IngestResult(series_id, None, "not a Bank of Canada series"))
            continue
        try:
            first = start_for(series_id, start)
            observations = client.series(spec.code, first)
            if earlier is not None and series_id in BOC_EARLIER:
                have = min(p for p, _ in observations)
                observations = [
                    (p, v) for p, v in earlier.vector(BOC_EARLIER[series_id], 0, first) if p < have
                ] + observations
            meta = SeriesMeta(
                id=series_id,
                source="boc",
                title=spec.title,
                units=spec.units,
                frequency=spec.frequency,
                seasonal_adjustment="Not Seasonally Adjusted",
                country=entry.country,
                dimension=entry.dimension,
                last_updated=None,
                cycle=entry.cycle,
                source_name=PUBLISHER,
                release_name=spec.release_name,
            )
            rows = store.record_latest(meta, observations, partial(release_date, spec), today)
        except (BocError, LoadHeld) as exc:
            session.rollback()
            log.warning("Bank of Canada ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        log.info("Ingested %s: %d new or revised periods", series_id, rows)
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results
