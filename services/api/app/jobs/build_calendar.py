"""Build the economic calendar from what the point-in-time store holds (ADR 0007).

For every weekly, monthly, quarterly or annual series (daily rates and prices are not releases):
one released event per period first published in the last year (release date, first print, the
previous period's value as known on that day), and one scheduled event for the next period, dated
by the day the supplier's own calendar gives (`fetch_release_dates`) or, where none has been
fetched, the series' usual release lag (rule 9: derived, erring late). A published day carries the
hour of the release when the publisher's schedule gives one (`app/data/release_times.py`); an
estimated day never carries an hour, is never on a weekend and says that it is an estimate.
Consensus and surprise are never produced here: they stay empty until a licensed feed fills them
(rule 8), and a row's consensus is kept when this job runs again.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.official_dates import (
    COVERS_FROM,
    OFFICIAL_BY_PERIOD,
    OFFICIAL_DATES,
    may_move,
    rescheduled,
)
from app.data.release_times import ESTIMATED, release_day, release_time
from app.domain.freshness import assess, frequency_code
from app.domain.surprise import surprise, surprise_score
from app.stores.db import as_utc
from app.stores.macro import MacroObservationRow, MacroSeriesRow, MacroStore
from app.stores.release_dates import ReleaseDateStore
from app.stores.taxonomy import EconomicEventRow

MISSED = timedelta(days=7)
WINDOW_DAYS = 365
# One period before the window, so the first event in it has a previous value.
BACK_DAYS = WINDOW_DAYS + 120


@dataclass(frozen=True)
class CalendarResult:
    released: int
    scheduled: int


def next_period(period: date, frequency: str) -> date:
    code = frequency_code(frequency)
    if code == "D":
        return period + timedelta(days=1)
    if code in ("W", "B"):
        return period + timedelta(days=7 if code == "W" else 14)
    months = {"M": 1, "Q": 3, "S": 6, "A": 12}[code]
    index = period.year * 12 + period.month - 1 + months
    return date(index // 12, index % 12 + 1, 1)


def _value_known_on(rows: list[MacroObservationRow], day: date) -> float | None:
    for r in rows:
        if r.realtime_start <= day <= r.realtime_end:
            return r.value
    return None


def _upsert(
    session: Session, existing: dict[tuple[str, date], EconomicEventRow], **fields
) -> EconomicEventRow:
    key = (fields["series_id"], fields["period"])
    row = existing.get(key)
    if row is None:
        row = EconomicEventRow(**fields)
        existing[key] = row
    else:  # consensus fields are not touched: they come from a different feed
        for name, value in fields.items():
            setattr(row, name, value)
    session.add(row)
    return row


def _drop_stale_hour(row: EconomicEventRow) -> None:
    """A schedule can have given a released period another day than the one it came out on. The
    calendar files a release by its hour, so an hour of another day, and who gave it, go."""
    if row.release_at is None:
        return
    zone = ZoneInfo(row.time_zone or "UTC")
    if as_utc(row.release_at).astimezone(zone).date() != row.release_date:
        row.release_at = row.release_time_utc = row.time_zone = row.time_source = None


def published_after(dates: list[date] | None, after: date) -> date | None:
    """The first day the supplier's own calendar gives that is later than `after`."""
    return next((d for d in dates or [] if d > after), None)


def working_day(day: date) -> date:
    """An estimate on a weekend moves to the Monday: later, never earlier (rule 9)."""
    return day + timedelta(days=max(0, 7 - day.weekday()) if day.weekday() >= 5 else 0)


def build(session: Session, today: date) -> CalendarResult:
    """Everything is worked out first and written in one short step at the end: a write that stays
    open while the rest is read locks the database for every other load."""
    with session.no_autoflush:
        result = _build(session, today)
    session.commit()
    return result


def _since(source: str, last_release: date, today: date) -> date:
    """From when a supplier's listed day can be a series' next one. Eurostat releases go out with
    some countries missing: a day over a week past, without the series, was not its release."""
    return max(last_release, today - MISSED) if source == "eurostat" else last_release


def _not_before(period: date, frequency: str, lags: list[int]) -> date | None:
    """The earliest day a Eurostat date can be this period's: its usual lag less half a period.

    One Eurostat release serves every country, and a country already ahead of it holds the period
    the release is for, so the next date on the calendar is not its next one. Lags of more than
    four periods are first loads of history, not releases, and say nothing.
    """
    length = (next_period(period, frequency) - period).days
    usual = sorted(lag for lag in lags if 0 < lag <= 4 * length)
    if len(usual) < 3:
        return None
    return period + timedelta(days=usual[len(usual) // 2] - length // 2)


def _build(session: Session, today: date) -> CalendarResult:
    store = MacroStore(session)
    supplier_dates = ReleaseDateStore(session).all()
    since = today - timedelta(days=WINDOW_DAYS)
    lag_releases = store.first_releases(today - timedelta(days=366 * 2))
    existing = {(e.series_id, e.period): e for e in session.scalars(select(EconomicEventRow))}
    # Only events with a consensus make a surprise; rows added below have none.
    with_consensus: dict[str, list[EconomicEventRow]] = defaultdict(list)
    for event in existing.values():
        if event.consensus_estimate is not None:
            with_consensus[event.series_id].append(event)
    released = scheduled = 0
    for series in session.scalars(select(MacroSeriesRow)):
        if frequency_code(series.frequency) == "D":
            continue  # daily rates and prices are not scheduled releases
        rows_by_period: dict[date, list[MacroObservationRow]] = defaultdict(list)
        for r in session.scalars(
            select(MacroObservationRow)
            .where(
                MacroObservationRow.series_id == series.id,
                MacroObservationRow.period >= since - timedelta(days=BACK_DAYS - WINDOW_DAYS),
            )
            .order_by(MacroObservationRow.period, MacroObservationRow.realtime_start)
        ):
            rows_by_period[r.period].append(r)
        periods = sorted(rows_by_period)
        for i, period in enumerate(periods):
            first = rows_by_period[period][0]
            if first.realtime_start < since or first.realtime_start > today:
                continue
            previous = (
                _value_known_on(rows_by_period[periods[i - 1]], first.realtime_start)
                if i > 0
                else None
            )
            row = _upsert(
                session,
                existing,
                series_id=series.id,
                period=period,
                release_date=first.realtime_start,
                status="released",
                previous_value=previous,
                actual_value=first.value,
            )
            _drop_stale_hour(row)
            history = [
                s
                for e in with_consensus[series.id]
                if e is not row
                and (s := surprise(e.actual_value, e.consensus_estimate)) is not None
            ]
            row.surprise_score = surprise_score(row.actual_value, row.consensus_estimate, history)
            released += 1

        last = series.last_period
        if last is None:
            continue
        lags = [
            (rel - p).days for p, rel in lag_releases.get(series.id, {}).items() if rel <= today
        ]
        fresh = assess(
            title=series.title,
            frequency=series.frequency,
            last_period=last,
            release_lags=lags,
            today=today,
        )
        if fresh.next_due is None:
            continue
        upcoming = next_period(last, series.frequency)
        if (series.id, upcoming) in existing and existing[
            (series.id, upcoming)
        ].status == "released":
            continue
        last_rows = rows_by_period.get(last)
        last_release = lag_releases.get(series.id, {}).get(last, last)
        if frequency_code(series.frequency) in ("Q", "S", "A"):
            # A later estimate of the last period is not the first of the next one, which
            # cannot come before its period has ended.
            ended = next_period(upcoming, series.frequency) - timedelta(days=1)
            last_release = max(last_release, ended)
        key = (series.source, series.release_name or "")
        official = OFFICIAL_DATES.get(key, ()) if fresh.next_due >= COVERS_FROM else ()
        if may_move(key):
            official = rescheduled(official, supplier_dates.get(key, []))[0]
        after = _since(series.source, last_release, today)
        ahead = series.source == "eurostat" and _not_before(upcoming, series.frequency, lags)
        if ahead:
            after = max(after, ahead - timedelta(days=1))
        # A day the publisher printed, else its stated rule, else the supplier's calendar.
        own = OFFICIAL_BY_PERIOD.get((*key, frequency_code(series.frequency)), {})
        published_day = (
            own.get(upcoming)
            or published_after(list(official), last_release)
            or release_day(series.id, series.source, upcoming)
            or published_after(supplier_dates.get(key), after)
        )
        day = published_day or working_day(fresh.next_due)
        moment = (
            release_time(series.id, series.source, day, series.release_name)
            if published_day
            else None
        )
        _upsert(
            session,
            existing,
            series_id=series.id,
            period=upcoming,
            release_date=day,
            release_at=moment.at if moment else None,
            time_zone=moment.zone if moment else None,
            time_source=(moment.source if moment else None) if published_day else ESTIMATED,
            release_time_utc=moment.at.time() if moment else None,
            status="scheduled",
            previous_value=last_rows[-1].value if last_rows else None,
            actual_value=None,
            surprise_score=None,
        )
        scheduled += 1
    return CalendarResult(released, scheduled)


def unmatched(session: Session, source: str, today: date) -> dict[str, list[str]]:
    """Upcoming days that are still estimates, by release: the series with no publisher's day."""
    rows = session.execute(
        select(MacroSeriesRow.release_name, MacroSeriesRow.id)
        .join(EconomicEventRow, EconomicEventRow.series_id == MacroSeriesRow.id)
        .where(
            MacroSeriesRow.source == source,
            MacroSeriesRow.lifecycle == "live",
            EconomicEventRow.status == "scheduled",
            EconomicEventRow.release_date >= today,
            EconomicEventRow.time_source == ESTIMATED,
        )
        .order_by(MacroSeriesRow.id)
    )
    found: dict[str, list[str]] = defaultdict(list)
    for name, series_id in rows:
        found[name or "(no release name)"].append(series_id)
    return dict(found)


def date_changes(session: Session, today: date) -> tuple[dict, dict]:
    """Where publishers' calendars disagree with the typed days: ({(source, release, new day):
    old day}, {(source, release): typed days the calendar disagrees with but may not move})."""
    calendars = ReleaseDateStore(session).all()
    moved: dict[tuple[str, str, date], date] = {}
    unlisted: dict[tuple[str, str], list[date]] = {}
    for key, typed in OFFICIAL_DATES.items():
        _, changes, gone = rescheduled(typed, calendars.get(key, []))
        if may_move(key):
            moved |= {(*key, new): old for new, old in changes.items()}
        else:
            gone = sorted({*gone, *changes.values()})
        if ahead := [d for d in gone if d >= today]:
            unlisted[key] = ahead
    return moved, unlisted
