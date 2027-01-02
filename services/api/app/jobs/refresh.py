"""Data refresh: load what the sources have published since, for the series that are due.

The admin panel's "Run refresh" button and a scheduler both start this. It does not reload the
whole catalog (hundreds of requests to sources that ask us to be gentle, rule 28): it asks only
for series whose next release has arrived or that are overdue, one ingest command per source, in
a fixed order that is only a run order, not a source preference (rule 38): FRED first because most
series come from it, then the agencies and aggregators. Each command is the same CLI
command a person would run, in its own process, so a crash or a slow source cannot take the API
down, and each ends with the release check as always (rule 2).

A step that fails for a transient reason (a 429, a timeout, a network error, a 5xx) is retried on
the capped ladder of rule 35, after the other sources have had their turn: about 15 s, 60 s, 5
min, 15 min and 1 h later, each wait varied by up to 20% so retries do not arrive in step. A step
still failing after the last rung is marked degraded. A supplier that refuses with a 403 is never
asked again; a 429 that outlasts the ladder blocks the supplier too. A blocked supplier stays
blocked, for every later run, until the owner clears it (rules 28 and 35). The release check runs
last.

A run is recorded in `job_runs` step by step, so the panel can show progress and what failed.

Each ingest command normally ends with the release check and the doctor, about three minutes
each. A refresh runs its commands with those deferred (`QUFIN_DEFER_RELEASE_CHECK=1`) and
finishes with one `check-data` step, so the run still ends with the release check (rule 2).
"""

import hashlib
import os
import random
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.connectors.base import URGENT_ENV
from app.connectors.policy import policy, supplier
from app.connectors.throttle import RUN_ENV, Throttle, pauses
from app.core.config import Settings
from app.data.candidates import CANDIDATE_BY_ID
from app.data.macro_catalog import BY_ID
from app.data.release_times import ESTIMATED, release_time
from app.domain.freshness import Freshness
from app.jobs.build_calendar import next_period
from app.jobs.check_data import LAG_WINDOW, check_positioning, macro_status
from app.jobs.ingest_staged import STAGED, staging_due
from app.schemas.admin import JobStep
from app.stores import arrivals
from app.stores.db import as_utc
from app.stores.held_loads import beat
from app.stores.jobs import (
    FAILED,
    SUCCEEDED,
    AttemptStore,
    BlockStore,
    JobStore,
    RefreshAttemptRow,
)
from app.stores.macro import DEFER_ENV, MacroSeriesRow, MacroStore, SeriesSummary
from app.stores.taxonomy import EconomicEventRow

JOB = "refresh"
HEARTBEAT = "refresh"  # how the daily check knows that a refresh ran
# The automatic refresh leaves its own: the dashboard button beats HEARTBEAT too, and would hide
# that the scheduler had stopped.
WATCHER = "refresh-watch"
CHECK_COMMAND = "check-data"
STAGING_COMMAND = "ingest-staged"
COUNT_ENV = "QUFIN_COUNT_REQUESTS"  # the command ends by saying how many requests it sent
REQUESTS_LINE = "requests sent:"
API_DIR = Path(__file__).resolve().parents[2]
LOCK_FILE = API_DIR / ".refresh.lock"  # one refresh at a time; tests point it elsewhere
CHUNK = 100  # series ids per command: a command line has a length limit

# Source -> the CLI command that ingests it, in the order they run.
SOURCE_COMMAND: dict[str, str] = {
    "fred": "ingest-fred",
    "ecb": "ingest-ecb",
    "eurostat": "ingest-eurostat",
    "ons": "ingest-ons",
    "boe": "ingest-boe",
    "mof": "ingest-mof",
    "estat": "ingest-estat",
    "mlit": "ingest-mlit",
    "statcan": "ingest-statcan",
    "fso": "ingest-fso",
    "snb": "ingest-snb",
    "censtatd": "ingest-censtatd",
    "hkma": "ingest-hkma",
    "riksbank": "ingest-riksbank",
    "bundesbank": "ingest-bundesbank",
    "nbs": "ingest-nbs",
    "nbu": "ingest-nbu",
    "statmd": "ingest-statmd",
    "cbn": "ingest-cbn",
    "indec": "ingest-indec",
    "wto": "ingest-wto",
    "datagovmy": "ingest-datagovmy",
    "scb": "ingest-scb",
    "boj": "ingest-boj",
    "banxico": "ingest-banxico",
    "boj_trade": "ingest-trade-volumes",
    "census_trade": "ingest-trade-volumes",
    "dosm": "ingest-trade-volumes",
    "ssb": "ingest-trade-volumes",
    "inegi": "ingest-inegi",
    "boc": "ingest-boc",
    "abs": "ingest-abs",
    "rba": "ingest-rba",
    "bis": "ingest-bis",
    "oecd": "ingest-oecd",
    "imf": "ingest-imf",
    "worldbank": "ingest-worldbank",
    "bcb": "ingest-bcb",
    "singstat": "ingest-singstat",
    "statsnz": "ingest-statsnz",
    "bls": "ingest-bls",
    "bea": "ingest-bea",
    "census": "ingest-census",
    "eia": "ingest-eia",
    "treasury": "ingest-treasury",
    "cftc": "ingest-cftc",
}
# Sources that need a free API key, and the setting that holds it.
KEY_SETTING = {
    "fred": "fred_api_key",
    "bls": "bls_api_key",
    "eia": "eia_api_key",
    "bea": "bea_api_key",
    "census": "census_api_key",
    "estat": "japan_e_stat_api_key",
    "wto": "wto_api_key",
    "banxico": "banco_de_mexico_api_key",
    "inegi": "inegi_api_key",
}

StepOutcome = Literal["ok", "overdue", "failed", "degraded"]

# Rule 35: the waits before each retry of a failing feed, in seconds, and the random variation.
RETRY_LADDER = (15, 60, 300, 900, 3600)
RETRY_JITTER = 0.2
_REFUSED = re.compile(r"returned 403")  # a 429 is retried on the ladder first (rule 35)
_TOO_MANY = re.compile(r"returned 429")
_TRANSIENT = re.compile(
    r"database is locked|timed out|returned (408|429|5\d\d)|request failed|kept failing"
)


@dataclass(frozen=True)
class Step:
    command: str
    source: str
    series_ids: tuple[str, ...]
    skip_reason: str | None = None
    run_id: str = ""  # set when the step is run, for the request record


@dataclass(frozen=True)
class StepResult:
    status: StepOutcome
    detail: str
    requests: dict[str, int] | None = None  # sent, by supplier; None: not known


Executor = Callable[[Step, int], StepResult]


# Rules 28 and 35: a scheduler may tick every 15 minutes, but a series is asked of its source only
# as often as it can plausibly have changed. From the first time it was asked for a release, it is
# asked every 15 minutes for 2 hours (to catch the publication), then hourly until 6 hours, then
# every 3 hours; once it is overdue (past its grace) it is asked once a day. A series the release
# check calls discontinued or in need of review is never asked automatically.
#
# Every wait ends on the clock (:00, :15, :30, :45; the hour; 00, 03, 06 ... UTC; once a day at
# DAILY_AT), so suppliers and series that wait are asked together. Counted from each series' own
# last ask, the asks drifted apart and a run started at a different minute every time.
FAST_WINDOW, FAST_GAP = timedelta(hours=2), timedelta(minutes=15)
MID_WINDOW, MID_GAP = timedelta(hours=6), timedelta(hours=1)
LATE_GAP = timedelta(hours=3)
OVERDUE_GAP = timedelta(hours=24)
DAILY_AT = timedelta(hours=6)  # UTC
EARLY_WINDOW = timedelta(hours=24)
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


# Rule 35: where the publisher's own calendar gives the moment of a release, nothing is asked before
# it, then the series is asked every 2 minutes for 30 minutes; after that the tiers above apply.
RELEASE_WINDOW, RELEASE_GAP = timedelta(minutes=30), timedelta(minutes=2)
WATCH_TICK = timedelta(minutes=15)  # the longest `refresh --watch` sleeps


# This file as the process loaded it, not as it stands now.
_LOADED = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def series_list_version() -> str:
    """A short mark of the series, sources and timetable this process knows. The watcher leaves it
    with its heartbeat: one started before a change keeps the old list and waits until restarted."""
    known = _LOADED + "\n".join(f"{i} {entry.source}" for i, entry in sorted(BY_ID.items()))
    return hashlib.sha256(known.encode()).hexdigest()[:12]


def upcoming_releases(session: Session, now: datetime) -> dict[str, datetime]:
    """Each series' next scheduled release moment that has not run out of its window: the
    calendar's `release_at` (UTC), soonest first."""
    rows = session.execute(
        select(EconomicEventRow.series_id, EconomicEventRow.release_at)
        .where(
            EconomicEventRow.status == "scheduled",
            EconomicEventRow.release_at.is_not(None),
            EconomicEventRow.release_at > now - RELEASE_WINDOW,
        )
        .order_by(EconomicEventRow.release_at)
    ).all()
    soonest: dict[str, datetime] = {}
    for series_id, at in rows:
        if at is not None:
            soonest.setdefault(series_id, as_utc(at))
    # An estimated day has no hour in the calendar. On that day the series is still asked at the
    # clock time its publisher keeps, in case the estimate is right.
    guesses = session.execute(
        select(MacroSeriesRow, EconomicEventRow.release_date)
        .join(EconomicEventRow, EconomicEventRow.series_id == MacroSeriesRow.id)
        .where(
            EconomicEventRow.status == "scheduled",
            EconomicEventRow.time_source == ESTIMATED,
            EconomicEventRow.release_date.between(
                now.date() - timedelta(days=1), now.date() + timedelta(days=1)
            ),
        )
    )
    for series, day in guesses:
        moment = release_time(series.id, series.source, day, series.release_name)
        if moment and now - RELEASE_WINDOW < moment.at <= now + timedelta(days=1):
            soonest.setdefault(series.id, moment.at)
    return soonest


def expected_releases(session: Session, now: datetime) -> dict[str, EconomicEventRow]:
    """Each series' next release in the calendar. Left out: a day before the period it is for has
    ended, unless its hour is recorded and still to come (a survey published within its month): it
    belongs to an earlier period or to another table of that release."""
    rows = session.execute(
        select(EconomicEventRow, MacroSeriesRow.frequency, MacroSeriesRow.last_period)
        .join(MacroSeriesRow, MacroSeriesRow.id == EconomicEventRow.series_id)
        .where(EconomicEventRow.status == "scheduled")
        .order_by(EconomicEventRow.release_date, EconomicEventRow.period)
    )
    soonest: dict[str, EconomicEventRow] = {}
    for event, frequency, last in rows:
        if last is not None and event.period <= last:
            continue
        ahead = event.release_at and as_utc(event.release_at) > now - RELEASE_WINDOW
        # A week named by its last day has ended the day after it.
        weekly = "ending" in frequency.lower()
        ended = event.period + timedelta(1) if weekly else next_period(event.period, frequency)
        if not ahead and event.release_date < ended:
            continue
        soonest.setdefault(event.series_id, event)
    return soonest


def seconds_to_next_tick(session: Session, now: datetime) -> float:
    """How long `refresh --watch` may sleep: until the next quarter of an hour, a release moment
    or the end of the gap inside a release window, whichever is first; never under 5 seconds."""
    wake = next_slot(now, WATCH_TICK)
    for at in upcoming_releases(session, now).values():
        wake = min(wake, at if at > now else now + RELEASE_GAP)
    return max(5.0, (wake - now).total_seconds())


def next_slot(after: datetime, gap: timedelta) -> datetime:
    """The first moment of the clock's `gap` grid after `after`: an ask at 14:50 that waits an
    hour is asked again at 15:00, with every other series that waits an hour."""
    start = _EPOCH + (DAILY_AT if gap >= timedelta(days=1) else timedelta(0))
    return start + ((after - start) // gap + 1) * gap


def backoff_gap(since_first_attempt: timedelta, overdue: bool) -> timedelta:
    """The shortest wait before a series is asked again."""
    if overdue:
        return OVERDUE_GAP
    if since_first_attempt < FAST_WINDOW:
        return FAST_GAP
    return MID_GAP if since_first_attempt < MID_WINDOW else LATE_GAP


@dataclass(frozen=True)
class Ask:
    """When the scheduler asks for a series next, and why."""

    at: datetime | None  # None: no date known, or never automatically
    due: bool  # now
    arrived: bool  # its release has arrived or passed: the button asks for it
    why: Literal["release", "scheduled", "retry", "overdue", "daily", "held"]


# An estimated day errs late (rule 9), which is right for what was public when and wrong for when
# to ask: the publisher is looked at from this long before it.
EARLY_ESTIMATE = timedelta(days=7)
NO_EARLY_LOOK = frozenset({"oecd"})  # its limit is tight, and it republishes others' figures


def early_look(source: str, period: date, frequency: str, estimate: date) -> date | None:
    """From when a series whose release day is only an estimate is asked once a day."""
    if supplier(source) in NO_EARLY_LOOK:
        return None
    return max(next_period(period, frequency), estimate - EARLY_ESTIMATE)


def next_ask(
    fresh: Freshness,
    tried: RefreshAttemptRow | None,
    last_period: date | None,
    today: date,
    now: datetime,
    expected: date | None = None,
    early_from: date | None = None,
) -> Ask:
    """The date-only timetable of one series: `plan` runs what is due, and the timetable page
    shows the rest, so the two cannot differ. `expected` is the calendar's day for the release:
    the series is asked from then on, not only from `next_due`, its usual lag, which errs late.
    `early_from` (`early_look`) starts a daily look before a day that is only an estimate."""
    days = [d for d in (fresh.next_due, expected) if d is not None]
    usual = fresh.next_due is not None and fresh.next_due <= today
    episode = last_period.isoformat() if last_period else ""
    if fresh.usable and not any(d <= today for d in days):
        if early_from and early_from <= today:
            look = now
            if tried is not None and tried.episode == episode:
                look = max(now, next_slot(as_utc(tried.last_attempt_at), OVERDUE_GAP))
            return Ask(look, due=look <= now, arrived=True, why="daily")
        day = min([*days, early_from] if early_from else days, default=None)
        at = datetime(day.year, day.month, day.day, tzinfo=UTC) if day else None
        return Ask(at, due=False, arrived=False, why="scheduled")
    if fresh.status in ("discontinued", "review"):
        return Ask(None, due=False, arrived=True, why="held")
    overdue = fresh.status == "overdue"
    at = now
    if tried is not None and tried.episode == episode:
        first, last = as_utc(tried.first_attempt_at), as_utc(tried.last_attempt_at)
        # The wait is set when the series is asked, so the time shown for it does not move.
        # Before its usual lag has passed the calendar may be early: after a day, ask daily.
        daily = overdue or (not usual and last - first >= EARLY_WINDOW)
        at = max(now, next_slot(last, backoff_gap(last - first, daily)))
    return Ask(at, due=at <= now, arrived=True, why="overdue" if overdue else "retry")


def release_ask(
    moment: datetime,
    tried: RefreshAttemptRow | None,
    now: datetime,
    every: timedelta = RELEASE_GAP,
) -> Ask:
    """The timetable at a known release minute: nothing before it, then `every` so often, the
    supplier's own pace (`app/connectors/policy.py`)."""
    if now < moment:
        return Ask(moment, due=False, arrived=False, why="release")
    at = now if tried is None else max(now, as_utc(tried.last_attempt_at) + every)
    return Ask(at, due=at <= now, arrived=True, why="release")


def series_asks(
    session: Session,
    today: date,
    now: datetime,
    attempts: Mapping[str, RefreshAttemptRow],
    moments: Mapping[str, datetime],
) -> Iterator[tuple[SeriesSummary, Ask]]:
    """Every served series with its next ask."""
    store = MacroStore(session)
    releases = store.first_releases(today - LAG_WINDOW)
    calendar = expected_releases(session, now)
    notices = Throttle().paused()

    def held_back(source: str, ask: Ask) -> Ask:
        """A supplier under a notice is not asked before its date."""
        noted = notices.get(supplier(source))
        if noted is None:
            return ask
        until = datetime.fromtimestamp(noted[0], UTC)
        return replace(ask, at=max(until, ask.at or until), due=False)

    for s in store.list_series():
        if s.meta.id not in BY_ID:
            continue
        tried = attempts.get(s.meta.id)
        moment = moments.get(s.meta.id)
        event = calendar.get(s.meta.id)
        early = None
        if event and event.time_source == ESTIMATED:
            early = early_look(s.meta.source, event.period, s.meta.frequency, event.release_date)
        timed = None
        if moment is not None:
            every = policy(s.meta.source).release_every
            timed = release_ask(moment, tried, now, every)
            if timed.arrived or early is None:
                yield s, held_back(s.meta.source, timed)
                continue
        fresh = macro_status(s.meta, s.last_period, releases.get(s.meta.id, {}), today).freshness
        expected = event.release_date if event else None
        ask = next_ask(fresh, tried, s.last_period, today, now, expected, early)
        # An hour guessed for an estimated day does not stop the daily look before it.
        if timed is not None and not (ask.why == "daily" and ask.due):
            ask = timed
        yield s, held_back(s.meta.source, ask)


def plan(
    session: Session,
    settings: Settings,
    today: date,
    *,
    now: datetime | None = None,
    force: bool = False,
) -> list[Step]:
    """The commands a refresh would run: only series that are due or overdue, grouped by source,
    and not asked too recently (the back-off above). `force` (the panel's button) ignores the
    back-off and includes series the release check holds for review. A series with a scheduled
    release moment is left alone until it, then asked every `RELEASE_GAP` for `RELEASE_WINDOW`."""
    now = now or datetime.now(UTC)
    store = MacroStore(session)
    attempts = AttemptStore(session).all()
    moments = {} if force else upcoming_releases(session, now)
    blocked = BlockStore(session).all()  # rule 28: not even the button calls a blocked supplier
    notices = pauses([*SOURCE_COMMAND, "cftc"])
    due: dict[str, list[str]] = defaultdict(list)
    for s, ask in series_asks(session, today, now, attempts, moments):
        if ask.arrived if force else ask.due:
            due[s.meta.source].append(s.meta.id)
    for market, ask in position_asks(session, today, attempts, now):
        if ask.arrived if force else ask.due:
            due["cftc"].append(market)
    steps: list[Step] = []
    known = [s for s in SOURCE_COMMAND if s in due]
    for source in [*known, *sorted(set(due) - set(SOURCE_COMMAND))]:
        ids = sorted(due[source])
        command = SOURCE_COMMAND.get(source)
        skip = None
        if notice := notices.get(source) or pauses([source]).get(source):
            skip = notice
        elif source in blocked:
            skip = (
                f"blocked after a refusal ({blocked[source].reason[:80]}); the owner must clear it"
            )
        elif command is None:
            skip = f"no ingest command for {source}"
        elif source in KEY_SETTING and getattr(settings, KEY_SETTING[source]) is None:
            skip = f"no {source.upper()} API key configured"
        for i in range(0, len(ids), CHUNK):
            steps.append(Step(command or "-", source, tuple(ids[i : i + CHUNK]), skip))
    # Once a day each, the button included; `moments` is empty for the button, so it races nothing.
    asked = {i: row.last_attempt_at for i, row in attempts.items()}
    staged = set(staging_due(session, today, asked=asked, blocked=blocked))
    staged |= set(staged_at_release(session, store, moments, attempts, blocked, now))
    if staged:
        steps.append(Step(STAGING_COMMAND, "staging", tuple(sorted(staged))))
    if any(step.skip_reason is None for step in steps):
        steps.append(Step(CHECK_COMMAND, "release check", ()))
    return steps


def position_asks(
    session: Session, today: date, attempts: Mapping[str, RefreshAttemptRow], now: datetime
) -> Iterator[tuple[str, Ask]]:
    """The markets of the CFTC positioning report. They are not in the macro store, so
    `series_asks` does not see them; asked every 3 hours once due, once a day when overdue."""
    for check in check_positioning(session, today):
        if check.last_period is None:  # never loaded: the first load is made by hand
            continue
        fresh = check.status.freshness
        ask = next_ask(fresh, None, check.last_period, today, now)
        tried = attempts.get(check.id)
        if ask.arrived:
            gap = OVERDUE_GAP if fresh.status == "overdue" else LATE_GAP
            at = now if tried is None else max(now, next_slot(as_utc(tried.last_attempt_at), gap))
            ask = Ask(at, due=at <= now, arrived=True, why=ask.why)
        yield check.id, ask


def staged_at_release(
    session: Session,
    store: MacroStore,
    moments: dict[str, datetime],
    attempts: dict,
    blocked: dict,
    now: datetime,
) -> list[str]:
    """Staged candidates to load now: a candidate competes with the series it is timed against
    (`serves`), so it is asked at that series' release moment, every `RELEASE_GAP` for
    `RELEASE_WINDOW`, like the series itself. Without this the pair's staged side is read once a
    day and the publisher-versus-FRED comparison is unfair. Blocked suppliers are left alone."""
    due: list[str] = []
    notices = Throttle().paused()
    for s in store.list_series((STAGED,)):
        cand = CANDIDATE_BY_ID.get(s.meta.id)
        moment = moments.get(cand.serves) if cand and cand.serves else None
        if cand is None or moment is None or now < moment or cand.source in blocked:
            continue
        if supplier(cand.source) in notices:
            continue
        tried = attempts.get(cand.id)
        if (
            tried is None
            or now - as_utc(tried.last_attempt_at) >= policy(cand.source).release_every
        ):
            due.append(cand.id)
    return sorted(due)


def record_attempts(session: Session, steps: Sequence[Step], now: datetime | None = None) -> None:
    """Note that the series of the steps about to run are being asked now, so the next tick leaves
    them alone for the back-off wait. Recorded before the run: a step that crashes still counts."""
    store = MacroStore(session)
    episodes: dict[str, str] = {}
    for step in steps:
        if step.skip_reason is not None:
            continue
        for series_id in step.series_ids:
            last = store.last_period(series_id)
            episodes[series_id] = last.isoformat() if last else ""
    if episodes:
        AttemptStore(session).record(episodes, now or datetime.now(UTC))


def _process_alive(pid: int) -> bool:
    """Whether a process still runs. On Windows `os.kill(pid, 0)` would end it, so ask instead."""
    if pid <= 0:
        return False
    if sys.platform == "win32":
        import ctypes

        query_limited, still_active = 0x1000, 259
        kernel = ctypes.windll.kernel32
        handle = kernel.OpenProcess(query_limited, False, pid)
        if not handle:
            return False
        code = ctypes.c_ulong()
        known = kernel.GetExitCodeProcess(handle, ctypes.byref(code))
        kernel.CloseHandle(handle)
        return bool(known) and code.value == still_active
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _abandoned(path: Path) -> bool:
    """The lock names its process; when that has gone, the lock need not wait out its age."""
    try:
        return not _process_alive(int(path.read_text(encoding="ascii")))
    except ValueError:  # just created, or not ours: leave it to its age
        return False


@contextmanager
def single_instance(path: Path, stale_after: float) -> Iterator[bool]:
    """A lock file so two scheduler ticks never run a refresh at once. Yields False when another
    refresh holds it. A lock whose process has gone, or older than `stale_after` seconds, is
    replaced: a closed watcher must not keep the next one waiting for hours."""
    path.parent.mkdir(parents=True, exist_ok=True)
    held = False
    try:
        for _ in range(2):
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                try:
                    young = time.time() - path.stat().st_mtime < stale_after
                    if young and not _abandoned(path):
                        break
                    path.unlink()
                except FileNotFoundError:
                    pass
                continue
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            held = True
            break
        yield held
    finally:
        if held:
            path.unlink(missing_ok=True)


def format_requests(sent: Mapping[str, int]) -> str:
    """The last line of a command the refresh ran: requests sent, by supplier."""
    return f"{REQUESTS_LINE} " + (" ".join(f"{s}={n}" for s, n in sorted(sent.items())) or "none")


def _requests_sent(lines: Sequence[str]) -> dict[str, int] | None:
    for line in reversed(lines):
        if line.startswith(REQUESTS_LINE):
            pairs = [p.rpartition("=") for p in line.removeprefix(REQUESTS_LINE).split()]
            return {source: int(n) for source, _, n in pairs if source}
    return None


def subprocess_executor(step: Step, timeout: int) -> StepResult:
    """Run one ingest command. Exit 1 with a release report is a finished run that found series
    still overdue (the source has not published); anything else non-zero is a failure."""
    ids = step.series_ids
    if step.command == STAGING_COMMAND:  # candidate ids are options, not positional arguments
        ids = tuple(arg for i in ids for arg in ("--only", i))
    cmd = [sys.executable, "-m", "app.cli", step.command, *ids]
    ingest = step.command not in (CHECK_COMMAND, STAGING_COMMAND)
    # A scheduled step catches releases: time-critical, so it may use a source's reserved requests.
    env = {**os.environ, COUNT_ENV: "1", RUN_ENV: step.run_id}
    if ingest:
        env |= {DEFER_ENV: "1", URGENT_ENV: "1"}
    try:
        done = subprocess.run(  # noqa: S603 - fixed argv, ids come from the catalog
            cmd, capture_output=True, text=True, timeout=timeout, cwd=API_DIR, env=env, check=False
        )
    except subprocess.TimeoutExpired:
        return StepResult("failed", f"timed out after {timeout} s")
    lines = [ln for ln in (done.stdout + "\n" + done.stderr).splitlines() if ln.strip()]
    sent = _requests_sent(lines)
    lines = [ln for ln in lines if not ln.startswith(REQUESTS_LINE)]
    return replace(_read_result(step, done.returncode, lines, ingest), requests=sent)


def _read_result(step: Step, code: int, lines: Sequence[str], ingest: bool) -> StepResult:
    notes = "".join(f"; {ln.removeprefix('NOTE: ')}" for ln in lines if ln.startswith("NOTE: "))
    if step.command == STAGING_COMMAND:
        summary = next((ln for ln in reversed(lines) if ln.startswith("staged:")), "")
        # Staged series are measured, not relied on: a failure is reported, never failing the run.
        return StepResult("ok" if code == 0 else "overdue", (summary + notes)[:300])
    if ingest:
        failed = [ln for ln in lines if "FAILED" in ln]
        deferred = [ln for ln in lines if "DEFERRED" in ln]  # the supplier's budget (rule 35)
        loaded = len(step.series_ids) - len(failed) - len(deferred)
        detail = f"{loaded} of {len(step.series_ids)} series loaded"
        if deferred:
            detail += f"; {len(deferred)} left for a later run (supplier limit or rest)"
        detail += notes
        if code == 0:
            return StepResult("ok", detail)
        detail += f"; {failed[0][:150]}" if failed else ""
        return StepResult("failed", detail if failed else " | ".join(lines[-3:])[:300])
    report = next((ln for ln in reversed(lines) if "on schedule" in ln), "")
    if code == 0:
        return StepResult("ok", report[:300])
    if code == 1 and report:
        return StepResult(
            "overdue", report[:300]
        )  # some series are overdue: the sources have not published
    return StepResult("failed", " | ".join(lines[-3:])[:300] or f"exit {code}")


def summarize_steps(steps: Sequence[Step]) -> list[JobStep]:
    return [
        JobStep(
            command=s.command,
            source=s.source,
            series=len(s.series_ids),
            series_ids=list(s.series_ids),
            status="skipped" if s.skip_reason else "pending",
            detail=s.skip_reason or "",
        )
        for s in steps
    ]


def refused(result: StepResult) -> bool:
    """The supplier said no at once (403): asking again risks a ban (rule 28)."""
    return result.status == "failed" and bool(_REFUSED.search(result.detail))


def throttled(result: StepResult) -> bool:
    """A 429: retried on the ladder; if it outlasts the ladder the supplier is blocked."""
    return result.status == "failed" and bool(_TOO_MANY.search(result.detail))


def transient(result: StepResult) -> bool:
    """A failure that may pass: worth a retry on the ladder (rule 35)."""
    return (
        result.status == "failed" and not refused(result) and bool(_TRANSIENT.search(result.detail))
    )


def ladder_wait(rung: int, rng: random.Random) -> float:
    """Seconds before retry number `rung` (0-based): the ladder step, varied by the jitter."""
    return RETRY_LADDER[rung] * (1 + rng.uniform(-RETRY_JITTER, RETRY_JITTER))


def execute(
    run_id: str,
    factory: sessionmaker[Session],
    steps: Sequence[Step],
    executor: Executor = subprocess_executor,
    step_timeout: int = 1800,
    *,
    sleep: Callable[[float], None] = time.sleep,
    rng: random.Random | None = None,
    budget_seconds: float | None = None,
) -> None:
    """Run the steps in order, saving progress after each; retry transient failures on the ladder
    of rule 35; run the release check last. Never raises: a run that cannot finish is recorded as
    failed. `budget_seconds` caps the time the ladder may take."""
    progress = summarize_steps(steps)
    rng = rng or random.Random()  # noqa: S311 - jitter, not security
    started = time.monotonic()
    try:
        with factory() as session:
            jobs = JobStore(session)

            def put(i: int, status: str, detail: str | None = None) -> None:
                update = {"status": status} | ({} if detail is None else {"detail": detail})
                progress[i] = progress[i].model_copy(update=update)
                jobs.set_steps(run_id, progress)

            def attempt(i: int) -> StepResult:
                began = progress[i].started_at or datetime.now(UTC)
                progress[i] = progress[i].model_copy(update={"started_at": began})
                put(i, "running")
                result = executor(replace(steps[i], run_id=run_id), step_timeout)
                before = progress[i].requests
                sent = result.requests
                if before and sent is not None:  # a retry adds to what the first try sent
                    sent = dict(Counter(before) + Counter(sent))
                progress[i] = progress[i].model_copy(
                    update={
                        "finished_at": datetime.now(UTC),
                        "requests": before if sent is None else sent,
                        "figures": arrivals.brought(session, run_id, steps[i].source),
                    }
                )
                put(i, result.status, result.detail)
                return result

            ingest = [i for i, s in enumerate(steps) if s.command != CHECK_COMMAND]
            checks = [i for i, s in enumerate(steps) if s.command == CHECK_COMMAND]
            failed = 0
            retry: list[int] = []
            blocked: set[str] = set(BlockStore(session).all())  # rule 28: until the owner clears it

            def block(source: str, reason: str) -> None:
                blocked.add(source)
                BlockStore(session).block(source, reason)

            for i in ingest:
                step = steps[i]
                if step.skip_reason:
                    continue
                if step.source in blocked:
                    put(i, "failed", "the supplier refused earlier in this run; not asking again")
                    failed += 1
                    continue
                result = attempt(i)
                if refused(result):
                    block(step.source, result.detail)
                if transient(result):
                    retry.append(i)
                else:
                    failed += result.status == "failed"
            ladder_used = False
            for rung in range(len(RETRY_LADDER)):
                if not retry:
                    break
                wait = ladder_wait(rung, rng)
                if (
                    budget_seconds is not None
                    and time.monotonic() - started + wait > budget_seconds
                ):
                    break
                for i in retry:
                    put(i, "running", f"retry {rung + 1} of {len(RETRY_LADDER)} in {wait:.0f} s")
                sleep(wait)
                ladder_used = rung == len(RETRY_LADDER) - 1
                again: list[int] = []
                for i in retry:
                    if steps[i].source in blocked:
                        put(i, "failed", "the supplier refused; not asking again (rule 28)")
                        failed += 1
                        continue
                    result = attempt(i)
                    if refused(result):
                        block(steps[i].source, result.detail)
                    if transient(result):
                        again.append(i)
                    else:
                        failed += result.status == "failed"
                retry = again
            for i in retry:  # still failing after the last rung, or out of time
                detail = progress[i].detail
                put(i, "degraded", f"still failing after the retries; {detail}")
                failed += 1
                if ladder_used and _TOO_MANY.search(detail):  # a 429 that outlasted the ladder
                    block(steps[i].source, detail)
            for i in checks:
                if not steps[i].skip_reason:
                    failed += attempt(i).status == "failed"
            jobs.finish(
                run_id,
                FAILED if failed else SUCCEEDED,
                f"{failed} of {len(steps)} steps failed" if failed else None,
                datetime.now(UTC),
            )
            # Whoever started it, the scheduler or the dashboard button (rule 36).
            beat(session, HEARTBEAT)
    except Exception as exc:
        with factory() as session:
            JobStore(session).finish(run_id, FAILED, f"{type(exc).__name__}: {exc}"[:300])
