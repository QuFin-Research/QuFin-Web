"""Ingest Hong Kong series (C&SD and HKMA) into the point-in-time macro store."""

import calendar
import logging
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from functools import partial

from sqlalchemy.orm import Session

from app.connectors.base import SourceError
from app.connectors.censtatd import CensTatdClient
from app.connectors.hkma import HkmaClient
from app.data.hk_ids import CSD_PUBLISHER, HK_BY_ID, HKMA_PUBLISHER, HkSeries
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)


def release_date(spec: HkSeries, period: date) -> date:
    """The period's release: `spec.release` months after its first month, on that day, or the
    next business day (rule 9: late is safe)."""
    months, day = spec.release
    month = period.month - 1 + months
    year, mon = period.year + month // 12, month % 12 + 1
    due = date(year, mon, min(day, calendar.monthrange(year, mon)[1]))
    while due.weekday() > 4:
        due += timedelta(days=1)
    return due


def joined(
    spec: HkSeries, observations: list[tuple[date, float]], start: date
) -> list[tuple[date, float]]:
    """The older periods from `start`, then the table, which wins every period it holds."""
    if not observations:
        return observations
    if spec.freq == "M" and spec.frequency == "Quarterly":
        # A quarter the table labels by its last month: date it by its first, as every quarter is.
        observations = [(date(p.year, p.month - 2, 1), v) for p, v in observations]
    first = min(p for p, _ in observations)
    return [(p, v) for p, v in spec.older if start <= p < first] + observations


def hkma_observations(client: HkmaClient, spec: HkSeries, start: date) -> list[tuple[date, float]]:
    """The field, with the fields of `also` added to it or taken off, where all are given."""
    total = dict(client.series(spec.locator, spec.sv, start))
    for name, sign in spec.also:
        other = dict(client.series(spec.locator, name, start))
        total = {p: v + sign * other[p] for p, v in total.items() if p in other}
    return sorted(total.items())


def ingest(
    client: CensTatdClient | HkmaClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
) -> list[IngestResult]:
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        spec, entry = HK_BY_ID.get(series_id), BY_ID.get(series_id)
        if spec is None or entry is None or spec.source != client.source:
            results.append(IngestResult(series_id, None, f"not a {client.source} series"))
            continue
        try:
            first = start_for(series_id, start)
            if isinstance(client, CensTatdClient):
                observations = client.series(
                    spec.locator, spec.freq, spec.sv, spec.sv_desc, spec.extra, first
                )
                observations = joined(spec, observations, first)
            else:
                observations = joined(spec, hkma_observations(client, spec, first), first)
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
                source_name=CSD_PUBLISHER if spec.source == "censtatd" else HKMA_PUBLISHER,
                release_name=spec.release_name,
            )
            rows = store.record_latest(meta, observations, partial(release_date, spec), today)
        except (SourceError, LoadHeld) as exc:
            session.rollback()
            log.warning("Hong Kong ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        log.info("Ingested %s: %d new or revised periods", series_id, rows)
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results
