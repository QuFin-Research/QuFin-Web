"""Ingest e-Stat (Japan) series into the point-in-time macro store."""

import logging
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta

from sqlalchemy.orm import Session

from app.connectors.estat import EstatClient, EstatError
from app.data.estat_ids import ESTAT_BY_ID
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)

PUBLISHER = "Statistics Bureau of Japan (via e-Stat)"


def cpi_release(period: date) -> date:
    """The national CPI comes out on the Friday of the month after (Tokyo's a week before): dated
    the 24th of the next month, or the next business day, erring late (rule 9)."""
    month = period.month + 1
    day = date(period.year + (month - 1) // 12, (month - 1) % 12 + 1, 24)
    while day.weekday() > 4:
        day += timedelta(days=1)
    return day


def ingest(
    client: EstatClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
) -> list[IngestResult]:
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        spec, entry = ESTAT_BY_ID.get(series_id), BY_ID.get(series_id)
        if spec is None or entry is None or entry.source != "estat":
            results.append(IngestResult(series_id, None, "not an e-Stat series"))
            continue
        try:
            observations = client.stats_data(
                spec.table, dict(spec.filters), start_for(series_id, start)
            )
            meta = SeriesMeta(
                id=series_id,
                source="estat",
                title=spec.title,
                units=spec.units,
                frequency="Monthly",
                seasonal_adjustment=spec.adjustment,
                country=entry.country,
                dimension=entry.dimension,
                last_updated=None,
                cycle=entry.cycle,
                source_name=PUBLISHER,
                release_name=spec.release_name,
            )
            rows = store.record_latest(meta, observations, cpi_release, today)
        except (EstatError, LoadHeld) as exc:
            session.rollback()
            log.warning("e-Stat ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        log.info("Ingested %s: %d new or revised periods", series_id, rows)
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results
