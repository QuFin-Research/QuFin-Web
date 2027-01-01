"""Ingest national-portal series (Rule 37 tier 3): Brazil's SGS and Singapore's Table Builder.

Both give current values with no vintages, so each period is dated by its usual release lag
(`app/data/national_calendar.py`), erring late.
"""

import calendar
import logging
import time
from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime, timedelta
from functools import partial

from sqlalchemy.orm import Session

from app.connectors.base import SourceError
from app.connectors.bcb import BcbClient, BcbError
from app.connectors.cbn import CbnClient
from app.connectors.datagovmy import DataGovMyClient
from app.connectors.indec import IndecClient
from app.connectors.nbu import NbuClient
from app.connectors.scb import ScbClient, ScbError
from app.connectors.singstat import SingStatClient, SingStatError
from app.connectors.statmd import StatmdClient
from app.connectors.statsnz import StatsNzClient
from app.data.ar_ids import AR_BY_ID, AR_COUNTRY, INDEC_PUBLISHER, indec_release
from app.data.gap_ids import BCB_BY_ID, BCB_COUNTRY, SINGSTAT_BY_ID, SINGSTAT_COUNTRY, BcbSeries
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.data.my_ids import MY_BY_ID, MY_COUNTRY, MySeries
from app.data.national_calendar import (
    brazil_credit_release,
    brazil_release,
    singapore_quarterly_release,
)
from app.data.national_cpi_ids import NATIONAL_CPI_BY_ID, NationalCpi
from app.data.nz_ids import NZ_BY_ID, NZ_COUNTRY, NzSeries
from app.data.se_ids import SCB_PUBLISHER, SE_BY_ID, SE_COUNTRY, SE_EARLIER, SeSeries
from app.data.sg_ids import SG_BY_ID, SG_COUNTRY, SgSeries
from app.data.trade_volume_ids import TradeVolume
from app.data.ua_ids import NBU_PUBLISHER, UA_BY_ID, UA_COUNTRY, UaSeries
from app.domain.joins import still_fits
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.jobs.older_history import Older, older_from_fred
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)

BCB_PUBLISHER = "Banco Central do Brasil (from IBGE and its own statistics)"
SINGSTAT_PUBLISHER = "Singapore Department of Statistics"
PAUSE_SECONDS = 2.0


def ingest_bcb(
    client: BcbClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> list[IngestResult]:
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for i, series_id in enumerate(series_ids):
        spec = BCB_BY_ID.get(series_id)
        entry = BY_ID.get(series_id)
        if spec is None or entry is None or entry.source != "bcb":
            results.append(IngestResult(series_id, None, "not a BCB series in the catalog"))
            continue
        if i:
            sleep(PAUSE_SECONDS)
        try:
            observations = brazil_observations(client, spec, start_for(series_id, start), today)
            meta = SeriesMeta(
                id=series_id,
                source="bcb",
                title=spec.title,
                units=spec.units,
                frequency="Monthly",
                seasonal_adjustment=spec.adjustment,
                country=BCB_COUNTRY,
                dimension=entry.dimension,
                last_updated=None,
                cycle=entry.cycle,
                source_name=BCB_PUBLISHER,
                release_name=spec.release,
            )
            release = brazil_credit_release if series_id in _BRAZIL_CREDIT else brazil_release
            rows = store.record_latest(meta, observations, release, today)
        except (BcbError, LoadHeld) as exc:
            session.rollback()
            log.warning("BCB ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        log.info("Ingested %s: %d new or revised months", series_id, rows)
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results


def _share(
    part: list[tuple[date, float]], whole: list[tuple[date, float]]
) -> list[tuple[date, float]]:
    """`part` as a percent of `whole`, for the periods both hold."""
    base = dict(whole)
    return [(p, 100 * v / base[p]) for p, v in part if base.get(p)]


_BRAZIL_CREDIT = frozenset({"BCB_29034", "BCB_29023"})  # out with the credit statistics


def brazil_observations(
    client: BcbClient, spec: BcbSeries, start: date, today: date
) -> list[tuple[date, float]]:
    """The series, or for one published only as monthly changes the index they make, with 100
    in the month before the first."""
    observations = client.series(spec.code, start, today)
    if not spec.chained:
        return observations
    level, out = 100.0, []
    for period, change in observations:
        level *= 1 + change / 100
        out.append((period, level))
    return out


def swedish_observations(
    client: ScbClient, spec: SeSeries, start: date
) -> list[tuple[date, float]]:
    found = client.series(spec.table, spec.select, start)
    have = min((p for p, _ in found), default=start)
    if spec.id in SE_EARLIER and have > start:
        table, select, factor = SE_EARLIER[spec.id]
        older = [(p, v * factor) for p, v in client.series(table, select, start)]
        if not still_fits(older, found):
            raise ScbError(f"table {table} no longer fits by its factor {factor}")
        return [o for o in older if o[0] < have] + found
    if not spec.also:
        return found
    more = dict(client.series(spec.table, spec.also, start))
    return [(p, v + more[p]) for p, v in found if p in more]


def malaysian_observations(
    client: DataGovMyClient, spec: MySeries, start: date
) -> list[tuple[date, float]]:
    found = client.series(spec.table, spec.field, spec.where, start)
    if not spec.over:
        return found
    return _share(found, client.series(spec.table, spec.over, spec.where, start))


def nz_observations(
    client: StatsNzClient, spec: NzSeries, start: date | None
) -> list[tuple[date, float]]:
    found = client.series(spec.file, spec.reference, spec.frequency, start, spec.member)
    if not spec.over:
        return found
    return _share(found, client.series(spec.file, spec.over, spec.frequency, start, spec.member))


def sg_release(
    spec: SgSeries | NzSeries | UaSeries | MySeries | SeSeries | TradeVolume | NationalCpi,
    period: date,
) -> date:
    """The period's release: `spec.release` months after its first month, on that day, or the
    next business day (rule 9: late is safe)."""
    months, day = spec.release
    month = period.month - 1 + months
    year, mon = period.year + month // 12, month % 12 + 1
    due = date(year, mon, min(day, calendar.monthrange(year, mon)[1]))
    while due.weekday() > 4:
        due += timedelta(days=1)
    return due


def singapore_observations(
    client: SingStatClient, spec: SgSeries, start: date | None = None
) -> list[tuple[date, float]]:
    """The row from `start`, with the producer's discontinued table before it where one exists.
    The current table wins for any period in both."""
    joined: dict[date, float] = {}
    if spec.earlier:
        joined.update(client.series(*spec.earlier, start))
    joined.update(client.series(spec.table, spec.row, start))
    return sorted(joined.items())


def _ingest_sg_series(
    client: SingStatClient, store: MacroStore, spec: SgSeries, start: date, today: date
) -> int:
    entry = BY_ID[spec.id]
    meta = SeriesMeta(
        id=spec.id,
        source="singstat",
        title=spec.title,
        units=spec.units,
        frequency=spec.frequency,
        seasonal_adjustment=spec.adjustment,
        country=SG_COUNTRY,
        dimension=entry.dimension,
        last_updated=None,
        cycle=entry.cycle,
        source_name=SINGSTAT_PUBLISHER,
        release_name=spec.release_name,
    )
    return store.record_latest(
        meta, singapore_observations(client, spec, start), partial(sg_release, spec), today
    )


def ingest_singstat(
    client: SingStatClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> list[IngestResult]:
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for i, series_id in enumerate(series_ids):
        entry = BY_ID.get(series_id)
        if series_id in SG_BY_ID and entry is not None:
            try:
                rows = _ingest_sg_series(
                    client, store, SG_BY_ID[series_id], start_for(series_id, start), today
                )
                results.append(IngestResult(series_id, rows))
            except (SingStatError, LoadHeld) as exc:
                session.rollback()
                log.warning("SingStat ingest of %s failed: %s", series_id, exc)
                results.append(IngestResult(series_id, None, str(exc)))
            continue
        spec = SINGSTAT_BY_ID.get(series_id)
        if spec is None or entry is None or entry.source != "singstat":
            results.append(IngestResult(series_id, None, "not a SingStat series in the catalog"))
            continue
        if i:
            sleep(PAUSE_SECONDS)
        try:
            observations = client.series(spec.table, spec.series_no, start_for(series_id, start))
            meta = SeriesMeta(
                id=series_id,
                source="singstat",
                title=spec.title,
                units=spec.units,
                frequency="Quarterly",
                seasonal_adjustment="Seasonally Adjusted",
                country=SINGSTAT_COUNTRY,
                dimension=entry.dimension,
                last_updated=None,
                cycle=entry.cycle,
                source_name=SINGSTAT_PUBLISHER,
                release_name=spec.release,
            )
            rows = store.record_latest(meta, observations, singapore_quarterly_release, today)
        except (SingStatError, LoadHeld) as exc:
            session.rollback()
            log.warning("SingStat ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        log.info("Ingested %s: %d new or revised quarters", series_id, rows)
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results


def ingest_statsnz(
    client: StatsNzClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
    older: Older = older_from_fred,
) -> list[IngestResult]:
    """New Zealand, from Stats NZ's release files. One series failing does not stop the rest."""
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        entry, spec = BY_ID.get(series_id), NZ_BY_ID.get(series_id)
        if entry is None or spec is None:
            results.append(IngestResult(series_id, None, "not a Stats NZ series in the catalog"))
            continue
        meta = SeriesMeta(
            id=spec.id,
            source="statsnz",
            title=spec.title,
            units=spec.units,
            frequency=spec.frequency,
            seasonal_adjustment=spec.adjustment,
            country=NZ_COUNTRY,
            dimension=entry.dimension,
            last_updated=None,
            cycle=entry.cycle,
            source_name="Stats NZ",
            release_name=spec.release_name,
        )
        try:
            begin = start_for(series_id, start)
            observations = older(series_id, begin) + nz_observations(client, spec, begin)
            rows = store.record_latest(meta, observations, partial(sg_release, spec), today)
        except (SourceError, LoadHeld) as exc:
            session.rollback()
            log.warning("Stats NZ ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results


def ingest_nbu(
    client: NbuClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
) -> list[IngestResult]:
    """Ukraine's business outlook index, from the National Bank's own workbook."""
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        entry, spec = BY_ID.get(series_id), UA_BY_ID.get(series_id)
        if entry is None or spec is None:
            results.append(IngestResult(series_id, None, "not an NBU series in the catalog"))
            continue
        meta = SeriesMeta(
            id=spec.id,
            source="nbu",
            title=spec.title,
            units=spec.units,
            frequency="Quarterly",
            seasonal_adjustment="Not Seasonally Adjusted",
            country=UA_COUNTRY,
            dimension=entry.dimension,
            last_updated=None,
            cycle=entry.cycle,
            source_name=NBU_PUBLISHER,
            release_name=spec.release_name,
        )
        try:
            observations = client.series(spec.row, start_for(series_id, start))
            rows = store.record_latest(meta, observations, partial(sg_release, spec), today)
        except (SourceError, LoadHeld) as exc:
            session.rollback()
            log.warning("NBU ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results


def moldova_observations(
    client: StatmdClient, store: MacroStore, start: date
) -> list[tuple[date, float]]:
    """The Bureau's published rate from 2000; before it, the rate worked out from the Bureau's
    index from 1995; before that, the IMF's rate already held (rule 40 point 6)."""
    published = client.published_rate()
    first = published[0][0]
    earlier = [o for o in client.computed_rate() if o[0] < first]
    if not earlier:
        raise LoadHeld("STATMD_CPI: the index table gives nothing before the published rate")
    imf = [
        (o.period, o.value)
        for o in store.as_of("IMF_CPI_MDA")
        if o.value is not None and o.period < earlier[0][0]
    ]
    return [o for o in imf + earlier + published if o[0] >= start]


def _ingest_national_cpi(
    session: Session,
    series_ids: Iterable[str],
    source: str,
    fetch: Callable[[MacroStore, str, date], list[tuple[date, float]]],
    start: date,
    today: date | None,
) -> list[IngestResult]:
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        entry, spec = BY_ID.get(series_id), NATIONAL_CPI_BY_ID.get(series_id)
        if entry is None or spec is None or spec.source != source:
            results.append(IngestResult(series_id, None, f"not a {source} series in the catalog"))
            continue
        meta = SeriesMeta(
            id=spec.id,
            source=source,
            title=spec.title,
            units="Percent",
            frequency="Monthly",
            seasonal_adjustment="Not Seasonally Adjusted",
            country=spec.country,
            dimension=entry.dimension,
            last_updated=None,
            cycle=entry.cycle,
            source_name=spec.publisher,
            release_name=spec.release_name,
        )
        try:
            observations = fetch(store, series_id, start_for(series_id, start))
            rows = store.record_latest(meta, observations, partial(sg_release, spec), today)
        except (SourceError, LoadHeld) as exc:
            session.rollback()
            log.warning("%s ingest of %s failed: %s", source, series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results


def ingest_statmd(
    client: StatmdClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
) -> list[IngestResult]:
    """Moldova's consumer prices, from the National Bureau of Statistics."""
    return _ingest_national_cpi(
        session,
        series_ids,
        "statmd",
        lambda store, _id, begin: moldova_observations(client, store, begin),
        start,
        today,
    )


def ingest_cbn(
    client: CbnClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
) -> list[IngestResult]:
    """Nigeria's headline inflation, from the Central Bank's table."""
    return _ingest_national_cpi(
        session,
        series_ids,
        "cbn",
        lambda _store, _id, begin: [o for o in client.headline_inflation() if o[0] >= begin],
        start,
        today,
    )


def ingest_indec(
    client: IndecClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
) -> list[IngestResult]:
    """Argentina's quarterly national accounts, from the government's open data service."""
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        entry, spec = BY_ID.get(series_id), AR_BY_ID.get(series_id)
        if entry is None or spec is None:
            results.append(IngestResult(series_id, None, "not an INDEC series in the catalog"))
            continue
        meta = SeriesMeta(
            id=spec.id,
            source="indec",
            title=spec.title,
            units=spec.units,
            frequency="Quarterly",
            seasonal_adjustment="Seasonally Adjusted",
            country=AR_COUNTRY,
            dimension=entry.dimension,
            last_updated=None,
            cycle=entry.cycle,
            source_name=INDEC_PUBLISHER,
            release_name=spec.release_name,
        )
        try:
            observations = client.series(spec.code, start_for(series_id, start))
            rows = store.record_latest(meta, observations, indec_release, today)
        except (SourceError, LoadHeld) as exc:
            session.rollback()
            log.warning("INDEC ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results


def ingest_datagovmy(
    client: DataGovMyClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
) -> list[IngestResult]:
    """Malaysia's Department of Statistics tables, from the open data portal."""
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        entry, spec = BY_ID.get(series_id), MY_BY_ID.get(series_id)
        if entry is None or spec is None:
            results.append(IngestResult(series_id, None, "not a data.gov.my series in the catalog"))
            continue
        meta = SeriesMeta(
            id=spec.id,
            source="datagovmy",
            title=spec.title,
            units=spec.units,
            frequency=spec.frequency,
            seasonal_adjustment=spec.adjustment,
            country=MY_COUNTRY,
            dimension=entry.dimension,
            last_updated=None,
            cycle=entry.cycle,
            source_name=spec.publisher,
            release_name=spec.release_name,
        )
        try:
            observations = malaysian_observations(client, spec, start_for(series_id, start))
            rows = store.record_latest(meta, observations, partial(sg_release, spec), today)
        except (SourceError, LoadHeld) as exc:
            session.rollback()
            log.warning("data.gov.my ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results


def ingest_scb(
    client: ScbClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
) -> list[IngestResult]:
    """Swedish series from Statistics Sweden's own database."""
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        entry, spec = BY_ID.get(series_id), SE_BY_ID.get(series_id)
        if entry is None or spec is None:
            results.append(
                IngestResult(series_id, None, "not a Statistics Sweden series in the catalog")
            )
            continue
        meta = SeriesMeta(
            id=spec.id,
            source="scb",
            title=spec.title,
            units=spec.units,
            frequency=spec.frequency,
            seasonal_adjustment=spec.adjustment,
            country=SE_COUNTRY,
            dimension=entry.dimension,
            last_updated=None,
            cycle=entry.cycle,
            source_name=SCB_PUBLISHER,
            release_name=spec.release_name,
        )
        try:
            observations = swedish_observations(client, spec, start_for(series_id, start))
            rows = store.record_latest(meta, observations, partial(sg_release, spec), today)
        except (SourceError, LoadHeld) as exc:
            session.rollback()
            log.warning("Statistics Sweden ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results
