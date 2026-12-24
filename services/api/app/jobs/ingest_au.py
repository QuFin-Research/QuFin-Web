"""Ingest Australia series from the ABS and the RBA into the point-in-time macro store."""

import calendar
import logging
from collections import defaultdict
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from functools import partial

from sqlalchemy.orm import Session

from app.connectors import abs_gfs
from app.connectors.abs_api import AbsApiClient, AbsApiError
from app.connectors.abs_gfs import GfsClient, GfsError
from app.connectors.rba_csv import RbaCsvClient, RbaCsvError
from app.data.au_ids import ABS_BY_ID, RBA_BY_ID, AbsSeries, GfsSpec, RbaSeries
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.data.mof_ids import next_business_day
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)


def release_date(release: tuple[int, int], period: date) -> date:
    """The period's release: `months` after its first month, on that day (clamped to the month's
    length), rolled forward off weekends (rule 9: late is safe)."""
    months, day = release
    month = period.month - 1 + months
    year, mon = period.year + month // 12, month % 12 + 1
    due = date(year, mon, min(day, calendar.monthrange(year, mon)[1]))
    while due.weekday() > 4:
        due += timedelta(days=1)
    return due


def _segment_release(
    released: dict[date, tuple[int, int]], default: tuple[int, int], period: date
) -> date:
    return release_date(released.get(period, default), period)


def _meta(spec: AbsSeries | RbaSeries, source: str, entry_country: str, entry) -> SeriesMeta:
    return SeriesMeta(
        id=spec.id,
        source=source,
        title=spec.title,
        units=spec.units,
        frequency=spec.frequency,
        seasonal_adjustment=spec.adjustment,
        country=entry_country,
        dimension=entry.dimension,
        last_updated=None,
        cycle=entry.cycle,
        source_name="Australian Bureau of Statistics"
        if source == "abs"
        else "Reserve Bank of Australia",
        release_name=spec.release_name,
    )


def gfs_observations(
    gfs: GfsClient, specs: tuple[GfsSpec, ...], today: date
) -> tuple[list[tuple[date, float]], dict[date, date]]:
    """A Government Finance Statistics series across the annual releases (newest value wins), and
    the release date of the release each value came from (rule 9)."""
    values: dict[date, float] = {}
    released: dict[date, date] = {}
    found = 0
    for year in range(today.year - 1, abs_gfs.FIRST_RELEASE - 1, -1):  # newest release first
        for spec in specs:
            if not spec.first <= year <= spec.last:
                continue
            book = gfs.workbook(abs_gfs.release_fy(year), spec.code)
            if book is None:
                continue  # not published yet
            found += 1
            if spec.column:
                got = {
                    abs_gfs.fy_start(book.fy): abs_gfs.snapshot(
                        book, spec.table, spec.rows, spec.column
                    )
                }
            else:
                got = abs_gfs.time_series(book, spec.table, spec.rows)
            for period, value in got.items():
                if period not in values:
                    values[period], released[period] = value, book.released
    if not found:
        raise GfsError("abs-gfs: no annual release found")
    return sorted(values.items()), released


def ingest_abs(
    client: AbsApiClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
    gfs: GfsClient | None = None,
) -> list[IngestResult]:
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        spec, entry = ABS_BY_ID.get(series_id), BY_ID.get(series_id)
        if spec is None or entry is None or entry.source != "abs":
            results.append(IngestResult(series_id, None, "not an ABS series"))
            continue
        try:
            first = start_for(series_id, start)
            observations: list[tuple[date, float]] = []
            released: dict[date, tuple[int, int]] = {}
            if spec.gfs:
                if gfs is None:
                    raise GfsError("abs-gfs client not given")
                observations, dated = gfs_observations(gfs, spec.gfs, today)
                rows = store.record_latest(
                    _meta(spec, "abs", entry.country, entry),
                    [(p, v) for p, v in observations if p >= first],
                    dated.__getitem__,
                    today,
                )
                log.info("Ingested %s: %d new or revised periods", series_id, rows)
                results.append(IngestResult(series_id, rows))
                continue
            if spec.segments:
                for seg in spec.segments:  # each period comes from exactly one segment
                    for period, value in client.series(
                        seg.flow, seg.key, spec.scale, max(first, seg.start)
                    ):
                        if max(first, seg.start) <= period < seg.stop:
                            observations.append((period, value))
                            released[period] = seg.release
            else:
                observations = client.series(spec.flow, spec.key, spec.scale, first)
            rows = store.record_latest(
                _meta(spec, "abs", entry.country, entry),
                sorted(observations),
                partial(_segment_release, released, spec.release),
                today,
            )
        except (AbsApiError, GfsError, LoadHeld) as exc:
            session.rollback()
            log.warning("ABS ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        log.info("Ingested %s: %d new or revised periods", series_id, rows)
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results


def ingest_rba(
    client: RbaCsvClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
) -> list[IngestResult]:
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    tables: dict[str, list[RbaSeries]] = defaultdict(list)
    for series_id in series_ids:
        spec, entry = RBA_BY_ID.get(series_id), BY_ID.get(series_id)
        if spec is None or entry is None or entry.source != "rba":
            results.append(IngestResult(series_id, None, "not an RBA series"))
        else:
            tables[spec.table].append(spec)
    for table, specs in tables.items():
        try:
            data = client.table(table, {s.code for s in specs})
        except RbaCsvError as exc:
            log.warning("RBA table %s failed: %s", table, exc)
            results.extend(IngestResult(s.id, None, str(exc)) for s in specs)
            continue
        for spec in specs:
            entry = BY_ID[spec.id]
            first = start_for(spec.id, start)
            points = [(d.replace(day=1) if spec.release else d, v) for d, v in data[spec.code]]
            if spec.history:
                try:
                    old = client.history(spec.history, {spec.code})[spec.code]
                except RbaCsvError as exc:
                    log.warning("RBA history %s failed: %s", spec.history, exc)
                    results.append(IngestResult(spec.id, None, str(exc)))
                    continue
                current_from = points[0][0]  # the table is the newer; the file fills what is before
                points = [(d, v) for d, v in old if d < current_from] + points
            observations = [(d, v) for d, v in points if d >= first]
            release = (
                next_business_day if spec.release is None else partial(release_date, spec.release)
            )
            try:
                rows = store.record_latest(
                    _meta(spec, "rba", entry.country, entry), observations, release, today
                )
            except (RbaCsvError, LoadHeld) as exc:  # pragma: no cover
                session.rollback()
                results.append(IngestResult(spec.id, None, str(exc)))
                continue
            log.info("Ingested %s: %d new or revised periods", spec.id, rows)
            results.append(IngestResult(spec.id, rows))
    store.analyze()
    return results
