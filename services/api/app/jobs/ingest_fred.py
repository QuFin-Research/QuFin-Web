"""Ingest FRED/ALFRED series (metadata and full vintage history) into the macro store."""

import logging
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.fred import FredClient, FredError, FredSeries
from app.data.h41_history import RELEASES
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, CatalogSeries, start_for
from app.data.source_baseline import PREDECESSORS
from app.data.withdrawn_values import KEPT
from app.domain.load_checks import LoadHeld
from app.stores.macro import OPEN_END, MacroSeriesRow, MacroStore, SeriesMeta, Vintage

log = logging.getLogger(__name__)
# A series' release and producers change rarely: asked again after this long (rule 28).
RELEASE_DETAILS_KEPT = timedelta(days=7)


@dataclass(frozen=True)
class IngestResult:
    series_id: str
    rows: int | None
    error: str | None = None


def release_details(
    client: FredClient, session: Session, entry: CatalogSeries
) -> tuple[str | None, str | None, date]:
    """(source name, release name, the day FRED was asked) for a series."""
    today = datetime.now(UTC).date()
    row = session.get(MacroSeriesRow, entry.id)
    asked = row.release_checked if row and row.release_name else None
    if row and asked and today - asked < RELEASE_DETAILS_KEPT:
        return entry.source_override or row.source_name, row.release_name, asked
    release = client.release(entry.id)
    name = entry.source_override or "; ".join(release.sources) or None
    return name, release.name or None, today


def ingest_series(
    client: FredClient,
    store: MacroStore,
    entry: CatalogSeries,
    observation_start: date = DEFAULT_OBSERVATION_START,
) -> int:
    info = client.series(entry.id)
    kept = _kept(store, entry, info, observation_start)
    if kept is not None:
        return kept
    source_name, release_name, asked_on = release_details(client, store.session, entry)
    vintages = client.vintages(entry.id, start_for(entry.id, observation_start))
    if entry.market:
        vintages = date_pre_archive_periods(vintages)
    vintages = keep_withdrawn(entry.id, not_before_period(vintages))
    if entry.id == "WALCL":
        vintages = older_weeks(vintages, start_for(entry.id, observation_start)) + vintages
    meta = SeriesMeta(
        id=info.id,
        source=entry.source,
        title=info.title,
        units=info.units,
        frequency=info.frequency,
        seasonal_adjustment=info.seasonal_adjustment,
        country=entry.country,
        dimension=entry.dimension,
        cycle=entry.cycle,
        last_updated=info.last_updated,
        source_name=source_name,
        release_name=release_name,
        release_checked=asked_on,
        delay_notice=info.delay_notice,
    )
    return store.replace_series(meta, vintages)


def _kept(
    store: MacroStore, entry: CatalogSeries, info: FredSeries, observation_start: date
) -> int | None:
    """The stored rows when the history need not be asked for: FRED stamps it as it was at the
    last read. Read whole again after a week, with the release details, so that a correction
    QuFin makes to what it stores reaches every series."""
    row = store.session.get(MacroSeriesRow, entry.id)
    asked = row.release_checked if row else None
    if observation_start != DEFAULT_OBSERVATION_START or row is None or asked is None:
        return None
    if datetime.now(UTC).date() - asked >= RELEASE_DETAILS_KEPT:
        return None
    # FRED can put a delay notice on a series without stamping its history as updated.
    if (row.source, row.lifecycle, row.delay_notice) != (entry.source, "live", info.delay_notice):
        return None
    return store.keep_if_unchanged(entry.id, info.last_updated)


def keep_withdrawn(series_id: str, vintages: Sequence[Vintage]) -> list[Vintage]:
    """FRED's own last value for a day it blanked by mistake, once the producer is known to publish
    the same value still. If FRED shows a value again, that one is used."""
    case = KEPT.get(series_id)
    if case is None:
        return list(vintages)
    blank = {
        v.period
        for v in vintages
        if v.value is None and v.realtime_start == case.on and v.realtime_end == OPEN_END
    }
    eve = case.on - timedelta(days=1)
    back = {
        v.period
        for v in vintages
        if v.period in blank and v.realtime_end == eve and v.value is not None
    }
    out = []
    for v in vintages:
        if v.period in back and v.realtime_end == eve:
            v = replace(v, realtime_end=OPEN_END)
        elif v.period in back and v.realtime_start == case.on:
            continue
        out.append(v)
    return out


def older_weeks(vintages: Sequence[Vintage], start: date) -> list[Vintage]:
    """Fed total assets before FRED's first week, each known from the day of its release."""
    have = min((v.period for v in vintages), default=date.max)
    return [
        Vintage(week, released, OPEN_END, value)
        for week, released, value in RELEASES
        if start <= week < have
    ]


def date_pre_archive_periods(vintages: Sequence[Vintage]) -> list[Vintage]:
    """Give periods older than the ALFRED archive a release date from the series' usual lag.

    ALFRED's first vintage holds the whole back history as if it were all published that day,
    which would hide years of an unrevised market series from point-in-time queries. Those
    periods are instead treated as published after the 95th percentile of the lag seen
    between a period and its first release once archiving began (a cautious estimate).
    """
    if not vintages:
        return list(vintages)
    archive_start = min(v.realtime_start for v in vintages)
    first_release: dict[date, Vintage] = {}
    for v in vintages:
        if (
            v.period not in first_release
            or v.realtime_start < first_release[v.period].realtime_start
        ):
            first_release[v.period] = v
    lags = sorted(
        (v.realtime_start - v.period).days
        for v in first_release.values()
        if v.realtime_start > archive_start and v.realtime_start >= v.period
    )
    if not lags:
        return list(vintages)
    lag = timedelta(days=lags[min(len(lags) - 1, int(len(lags) * 0.95))])
    result = []
    for v in vintages:
        if v is first_release[v.period] and v.realtime_start == archive_start:
            # Also periods after the archive start: ALFRED sometimes loads years of later data
            # into its first vintage (DEXCAUS, DEXJPUS), which must not be readable early.
            known = min(v.period + lag, v.realtime_end)
            if known != v.realtime_start:
                v = replace(v, realtime_start=known)
        result.append(v)
    return result


def not_before_period(vintages: Sequence[Vintage]) -> list[Vintage]:
    """No value is known before its own period begins (rule 6).

    ALFRED occasionally stamps a value with a vintage date earlier than the period it measures.
    Such a row is moved to the period's first day; one that would end before that is dropped.
    """
    result = []
    for v in vintages:
        if v.realtime_start < v.period:
            if v.realtime_end < v.period:
                continue
            v = replace(v, realtime_start=v.period)
        result.append(v)
    return result


def stale_series(store: MacroStore) -> list[str]:
    """Served series the catalog no longer lists. The predecessors of a source switch are
    kept: their history stays readable as of dates before the switch (rule 16)."""
    return [
        s.meta.id
        for s in store.list_series()
        if s.meta.id not in BY_ID and s.meta.id not in PREDECESSORS
    ]


def replaced_series(session: Session) -> dict[str, str]:
    """Stale series whose country and indicator another live series now serves: old id to new id.
    These were replaced, so they are retired with their history and never deleted (rule 16)."""
    codes = {
        series_id: code.rsplit(".", 2)[0]  # without the frequency and the adjustment
        for series_id, code in session.execute(
            select(MacroSeriesRow.id, MacroSeriesRow.canonical_code).where(
                MacroSeriesRow.lifecycle == "live"
            )
        )
        if code
    }
    serving = {pair: i for i, pair in codes.items() if i in BY_ID}
    return {
        i: serving[codes[i]] for i in stale_series(MacroStore(session)) if codes.get(i) in serving
    }


def prune(session: Session) -> list[str]:
    """Delete stored series that are no longer in the catalog and that nothing replaced; returns
    their ids."""
    store = MacroStore(session)
    kept = replaced_series(session)
    removed = [i for i in stale_series(store) if i not in kept]
    for series_id in removed:
        store.delete_series(series_id)
        log.info("Removed %s: no longer in the catalog", series_id)
    return removed


def ingest(
    client: FredClient,
    session: Session,
    series_ids: Iterable[str],
    observation_start: date = DEFAULT_OBSERVATION_START,
) -> list[IngestResult]:
    """Ingests each series in its own transaction; one failure does not stop the rest."""
    store = MacroStore(session)
    results = []
    for series_id in series_ids:
        entry = BY_ID.get(series_id)
        if entry is None:
            results.append(IngestResult(series_id, None, "not in the macro catalog"))
            continue
        try:
            rows = ingest_series(client, store, entry, observation_start)
        except (FredError, LoadHeld) as exc:
            session.rollback()
            log.warning("FRED ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        log.info("Ingested %s: %d vintage rows", series_id, rows)
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results
