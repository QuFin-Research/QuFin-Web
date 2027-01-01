"""The release watchdog: what should have arrived by now and has not (rules 2 and 36).

It reads the calendar and the stored data only. It asks no supplier and takes no part in loading, so
whatever holds up a load cannot also keep quiet about it. Only releases with a confirmed time are
watched: an estimated day has no hour to be late against.
"""

import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.policy import supplier
from app.connectors.throttle import Throttle, paused_text
from app.data.release_times import ESTIMATED
from app.stores.db import as_utc
from app.stores.held_loads import HeartbeatRow, beat
from app.stores.jobs import RefreshAttemptRow
from app.stores.macro import MacroSeriesRow
from app.stores.taxonomy import EconomicEventRow

JOB = "watchdog"
LOOK_BACK = timedelta(days=2)  # older than this is the release check's to report, as overdue
# How long after its time a release may be missing before an admin is told.
PAGE_AFTER = {"A": timedelta(minutes=2), "B": timedelta(minutes=15), "C": timedelta(minutes=60)}
_TIER_A = re.compile(r"^(Employment Situation|Consumer Price Index|Producer Price Index)$")
_TIER_B = re.compile(
    r"GDP|Gross Domestic|CPI|[Cc]onsumer [Pp]rice|HICP|Labou?r|Employment|Retail|"
    r"Industrial [Pp]roduction|[Ii]nternational [Tt]rade|Job Openings|[Pp]olicy rate"
)


@dataclass(frozen=True)
class Late:
    release: str
    source: str
    tier: str
    due: datetime
    series: tuple[str, ...]
    last_asked: datetime | None
    notice: str = ""  # the owner's notice for this supplier, if one is in force

    def key(self) -> str:
        return f"{self.source}|{self.release}|{self.due.isoformat()}"

    def text(self) -> str:
        asked = f"last asked {self.last_asked:%H:%M} UTC" if self.last_asked else "never asked"
        return (
            f"{self.release} ({self.source.upper()}, tier {self.tier}) was due "
            f"{self.due:%d %b %H:%M} UTC and is missing for {len(self.series)} series; {asked}"
            + (f"; {self.notice}" if self.notice else "")
        )


def tier(country: str, release: str) -> str:
    if country == "US" and _TIER_A.search(release):
        return "A"
    return "B" if _TIER_B.search(release) else "C"


def late(session: Session, now: datetime) -> list[Late]:
    """Releases past their deadline, one row per release, the most important first."""
    rows = session.execute(
        select(MacroSeriesRow, EconomicEventRow, RefreshAttemptRow.last_attempt_at)
        .join(EconomicEventRow, EconomicEventRow.series_id == MacroSeriesRow.id)
        .outerjoin(RefreshAttemptRow, RefreshAttemptRow.series_id == MacroSeriesRow.id)
        .where(
            MacroSeriesRow.lifecycle == "live",
            EconomicEventRow.status == "scheduled",
            EconomicEventRow.release_at.is_not(None),
            EconomicEventRow.release_at > now - LOOK_BACK,
            EconomicEventRow.release_at < now - min(PAGE_AFTER.values()),
        )
    ).all()
    found: dict[tuple[str, str, datetime], Late] = {}
    notices = Throttle().paused()
    for series, event, asked in rows:
        if series.last_period is not None and series.last_period >= event.period:
            continue  # it arrived; the calendar has not been rebuilt yet
        release = series.release_name or series.title
        level, at = tier(series.country, release), event.release_at
        if at is None or now - as_utc(at) < PAGE_AFTER[level]:
            continue
        due = as_utc(at)
        key = (series.source, release, due)
        held = found.get(key)
        times = [held.last_asked] if held and held.last_asked else []
        if asked:
            times.append(as_utc(asked))
        found[key] = Late(
            release,
            series.source,
            min(level, held.tier if held else level),
            due,
            (*(held.series if held else ()), series.id),
            max(times, default=None),
            paused_text(*noted) if (noted := notices.get(supplier(series.source))) else "",
        )
    return sorted(found.values(), key=lambda item: (item.tier, item.due))


SOON = timedelta(hours=48)


@dataclass(frozen=True)
class Undated:
    release: str
    source: str
    day: date  # QuFin's own estimate
    series: int

    def key(self) -> str:
        return f"undated|{self.source}|{self.release}|{self.day.isoformat()}"

    def text(self) -> str:
        return (
            f"{self.release} ({self.source.upper()}) is due about {self.day:%d %b} and no "
            f"publisher's date is recorded ({self.series} series)"
        )


def undated(session: Session, now: datetime) -> list[Undated]:
    """Major releases (tier A or B) expected within 48 hours on an estimated day only."""
    rows = session.execute(
        select(MacroSeriesRow, EconomicEventRow.release_date)
        .join(EconomicEventRow, EconomicEventRow.series_id == MacroSeriesRow.id)
        .where(
            MacroSeriesRow.lifecycle == "live",
            EconomicEventRow.status == "scheduled",
            EconomicEventRow.time_source == ESTIMATED,
            EconomicEventRow.release_date.between(now.date(), (now + SOON).date()),
        )
    ).all()
    found: Counter[tuple[date, str, str]] = Counter()
    for series, day in rows:
        release = series.release_name or series.title
        if tier(series.country, release) != "C":
            found[(day, series.source, release)] += 1
    return [Undated(name, source, day, n) for (day, source, name), n in sorted(found.items())]


def newly_late(session: Session, now: datetime | None = None) -> list[str]:
    """What to page about now: each late or undated release once, however often the watcher
    looks."""
    now = now or datetime.now(UTC)
    row = session.get(HeartbeatRow, JOB)
    paged = set(json.loads(row.detail or "[]")) if row else set()
    items: list[Late | Undated] = [*late(session, now), *undated(session, now)]
    beat(session, JOB, json.dumps([item.key() for item in items]), now)
    return [item.text() for item in items if item.key() not in paged]
