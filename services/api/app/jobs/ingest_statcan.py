"""Ingest Statistics Canada series into the point-in-time macro store."""

import calendar
import logging
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from functools import partial

from sqlalchemy.orm import Session

from app.connectors.statcan import StatcanClient, StatcanError
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.data.statcan_ids import EARLIER, STATCAN_BY_ID, StatcanSeries
from app.domain.joins import still_fits
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)

PUBLISHER = "Statistics Canada"


def release_date(spec: StatcanSeries, period: date) -> date:
    """The period's release: `spec.release` months after its first month, on that day, or the
    next business day (rule 9: late is safe)."""
    months, day = spec.release
    month = period.month - 1 + months
    year, mon = period.year + month // 12, month % 12 + 1
    due = date(year, mon, min(day, calendar.monthrange(year, mon)[1]))
    while due.weekday() > 4:
        due += timedelta(days=1)
    return due


def statcan_observations(
    client: StatcanClient, spec: StatcanSeries, first: date
) -> list[tuple[date, float]]:
    """The present table, continued backwards by the archived ones."""
    observations = client.vector(spec.vector, spec.scalar, first)
    for older in EARLIER.get(spec.id, ()):
        have = min((p for p, _ in observations), default=first)
        if have <= first:
            break  # nothing older was asked for
        factor = 10.0 ** (older.scalar - spec.scalar) * older.factor
        published = client.vector(older.vector, older.scalar, first)
        if older.minus is not None:
            less = dict(client.vector(older.minus, older.scalar, first))
            published = [(p, v - less[p]) for p, v in published if p in less]
        table = [(p, v * factor) for p, v in published]
        if older.factor != 1.0 and not still_fits(table, observations):
            raise StatcanError(f"table {older.table} no longer fits by its factor {older.factor}")
        observations = [(p, v) for p, v in table if p < have] + observations
    return observations


def ingest(
    client: StatcanClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
) -> list[IngestResult]:
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        spec, entry = STATCAN_BY_ID.get(series_id), BY_ID.get(series_id)
        if spec is None or entry is None or entry.source != "statcan":
            results.append(IngestResult(series_id, None, "not a Statistics Canada series"))
            continue
        try:
            first = start_for(series_id, start)
            observations = statcan_observations(client, spec, first)
            meta = SeriesMeta(
                id=series_id,
                source="statcan",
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
            rows = store.record_latest(meta, observations, partial(release_date, spec), today)
        except (StatcanError, LoadHeld) as exc:
            session.rollback()
            log.warning("Statistics Canada ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        log.info("Ingested %s: %d new or revised periods", series_id, rows)
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results
