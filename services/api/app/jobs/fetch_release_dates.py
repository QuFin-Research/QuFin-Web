"""Fetch the release dates a data supplier publishes (rule 9), so the calendar shows the
supplier's day and not an estimate.

- FRED: for every release its series belong to, the days the release came out and the days it is
  scheduled for (FRED takes these from the agencies' own calendars, which the BLS and others do
  not let QuFin read directly, rule 28).
- Eurostat: its own release calendar (iCal).

A supplier that refuses is left alone (rule 28) and a failure for one release never stops the
others; the calendar keeps the estimate for anything not fetched.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.base import SourceError
from app.connectors.bea import BeaCalendarClient
from app.connectors.bis import BisCalendarClient
from app.connectors.census import CensusCalendarClient
from app.connectors.eurostat import EurostatCalendarClient
from app.connectors.fred import FredClient
from app.connectors.ons import OnsCalendarClient
from app.connectors.throttle import pauses
from app.data.census_ids import CENSUS_RELEASES
from app.data.published_calendars import (
    BEA_TITLES,
    BIS_TITLES,
    EUROSTAT_TITLES,
    ONS_TITLES,
    eurostat_title,
)
from app.stores.jobs import BlockStore
from app.stores.macro import MacroSeriesRow
from app.stores.release_dates import ReleaseDateStore

LOOK_BACK_DAYS = 45  # enough history to date the latest release of a monthly series


@dataclass
class FetchResult:
    stored: dict[tuple[str, str], int] = field(default_factory=dict)
    failed: list[str] = field(default_factory=list)


def fred_releases(session: Session) -> dict[str, str]:
    """One series per release name FRED files our series under: {release name: series id}."""
    found: dict[str, str] = {}
    for row in session.scalars(
        select(MacroSeriesRow)
        .where(MacroSeriesRow.source == "fred", MacroSeriesRow.lifecycle != "staged")
        .order_by(MacroSeriesRow.id)
    ):
        if row.release_name:
            found.setdefault(row.release_name, row.id)
    return found


def fetch(
    session: Session,
    today: date,
    fred: FredClient | None = None,
    eurostat: EurostatCalendarClient | None = None,
    bea: BeaCalendarClient | None = None,
    now: datetime | None = None,
    census: CensusCalendarClient | None = None,
    ons: OnsCalendarClient | None = None,
    bis: BisCalendarClient | None = None,
) -> FetchResult:
    store = ReleaseDateStore(session)
    calendars = ("fred", "bea", "census", "ons", "bis", "eurostat")
    blocked = set(BlockStore(session).all()) | set(pauses(calendars))
    since = today - timedelta(days=LOOK_BACK_DAYS)
    result = FetchResult()
    if fred is not None and "fred" not in blocked:
        for name, series_id in fred_releases(session).items():
            try:
                dates = fred.release_dates(fred.release_id(series_id), since)
            except SourceError as exc:
                result.failed.append(f"fred {name}: {exc}")
                continue
            result.stored[("fred", name)] = store.replace("fred", name, dates, since, now)
    if bea is not None and "bea" not in blocked:
        _bea_dates(store, bea, since, now, result)
    if census is not None and "census" not in blocked:
        _census_dates(store, census, since, now, result)
    if ons is not None and "ons" not in blocked:
        _ons_dates(store, ons, since, now, result)
    if bis is not None and "bis" not in blocked:
        _bis_dates(store, bis, since, now, result)
    if eurostat is not None and "eurostat" not in blocked:
        try:
            calendar = eurostat.release_calendar()
        except SourceError as exc:
            result.failed.append(f"eurostat calendar: {exc}")
            calendar = []
        by_key: dict[tuple[str, str], set[date]] = {}
        for title, day in calendar:
            for key in EUROSTAT_TITLES.get(eurostat_title(title), ()):
                by_key.setdefault(key, set()).add(day)
        for (source, name), days in by_key.items():
            result.stored[(source, name)] = store.replace(source, name, sorted(days), since, now)
    return result


def _bea_dates(
    store: ReleaseDateStore,
    bea: BeaCalendarClient,
    since: date,
    now: datetime | None,
    result: FetchResult,
) -> None:
    """BEA's own schedule, joined with the dates already held for the same release."""
    try:
        moments = bea.release_moments()
    except SourceError as exc:
        result.failed.append(f"bea release dates: {exc}")
        return
    days: dict[tuple[str, str], set[date]] = {}
    for title, keys in BEA_TITLES.items():
        for at in moments.get(title, []):
            local = at.astimezone(ZoneInfo("America/New_York"))
            if (local.hour, local.minute) == (8, 30):
                for key in keys:
                    days.setdefault(key, set()).add(local.date())
    for key, found in days.items():
        held = set(store.dates(*key))
        result.stored[key] = store.replace(*key, sorted(held | found), since, now)


def _census_dates(
    store: ReleaseDateStore,
    census: CensusCalendarClient,
    since: date,
    now: datetime | None,
    result: FetchResult,
) -> None:
    """The Census Bureau's own release schedule, for the releases our series are filed under."""
    try:
        calendar = census.release_calendar()
    except SourceError as exc:
        result.failed.append(f"census calendar: {exc}")
        return
    days: dict[str, set[date]] = {}
    for title, day in calendar:
        if title in CENSUS_RELEASES:
            days.setdefault(title, set()).add(day)
    for title, found in days.items():
        result.stored[("census", title)] = store.replace("census", title, sorted(found), since, now)


def _ons_dates(
    store: ReleaseDateStore,
    ons: OnsCalendarClient,
    since: date,
    now: datetime | None,
    result: FetchResult,
) -> None:
    """The ONS's own calendar: Confirmed events only, dated by the London day of the release."""
    try:
        events = ons.release_events()
    except SourceError as exc:
        result.failed.append(f"ons calendar: {exc}")
        return
    days: dict[str, set[date]] = {}
    for title, at, status in events:
        if status != "Confirmed" or "time series" in title.lower():
            continue
        for prefix, name in ONS_TITLES:
            if title.lower().startswith(prefix.lower()):
                days.setdefault(name, set()).add(at.astimezone(ZoneInfo("Europe/London")).date())
    for name, found in days.items():
        result.stored[("ons", name)] = store.replace("ons", name, sorted(found), since, now)


def _bis_dates(
    store: ReleaseDateStore,
    bis: BisCalendarClient,
    since: date,
    now: datetime | None,
    result: FetchResult,
) -> None:
    """The BIS's own calendar: each publication's day (GMT), revisions left out."""
    try:
        items = bis.release_moments()
    except SourceError as exc:
        result.failed.append(f"bis calendar: {exc}")
        return
    days: dict[str, set[date]] = {}
    for title, at in items:
        statistic, _, kind = title.partition(" / ")
        name = BIS_TITLES.get(statistic.rsplit(", ", 1)[0])
        if name and "revision" not in kind.lower():
            days.setdefault(name, set()).add(at.date())
    for name, found in days.items():
        result.stored[("bis", name)] = store.replace("bis", name, sorted(found), since, now)
