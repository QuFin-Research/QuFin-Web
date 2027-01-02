"""The refresh timetable page: when each supplier is asked next, when it
was last really contacted, and what each recent run did.

Nothing here is typed in: the waits are the constants `app/jobs/refresh.py` runs on, the next asks
come from the same functions its plan uses, and the contacts come from the run records.
"""

from collections import Counter, defaultdict
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy.orm import Session

from app.connectors.policy import allowed, supplier
from app.connectors.policy import policy as supplier_policy
from app.connectors.throttle import Throttle, pauses
from app.core.config import Settings
from app.data.candidates import CANDIDATE_BY_ID
from app.data.release_times import ESTIMATED
from app.data.schedule_status import schedule_status
from app.jobs import refresh
from app.jobs.ingest_staged import staged_candidates, staging_due
from app.jobs.ops_alerts import WATCH_SILENT
from app.jobs.publisher_news import publisher_news
from app.schemas.admin import (
    AskTier,
    JobRun,
    JobStep,
    RefreshChecks,
    RefreshPolicy,
    RefreshTimetable,
    RunContacts,
    RunSource,
    ScheduledCheck,
    SourceState,
    SourceTimetable,
    StagingState,
)
from app.stores.db import as_utc
from app.stores.held_loads import HeartbeatRow
from app.stores.jobs import AttemptStore, BlockStore, JobStore
from app.stores.macro import MacroStore, SeriesSummary

RUNS_READ = 500  # how far back a contact is looked for
RUNS_SHOWN = 12
DAYS = 7
STAGING = "staging"
RELEASE_CHECK = "release check"


def policy(settings: Settings, now: datetime) -> RefreshPolicy:
    def minutes(wait: timedelta) -> float:
        return wait.total_seconds() / 60

    return RefreshPolicy(
        look_every_minutes=minutes(refresh.WATCH_TICK),
        release_every_minutes=minutes(refresh.RELEASE_GAP),
        release_for_minutes=minutes(refresh.RELEASE_WINDOW),
        tiers=[
            AskTier(until_hours=minutes(until) / 60 if until else None, every_minutes=minutes(gap))
            for until, gap in (
                (refresh.FAST_WINDOW, refresh.FAST_GAP),
                (refresh.MID_WINDOW, refresh.MID_GAP),
                (None, refresh.LATE_GAP),
            )
        ],
        overdue_every_hours=minutes(refresh.OVERDUE_GAP) / 60,
        overdue_at=refresh.next_slot(now, refresh.OVERDUE_GAP),
        retry_waits_seconds=list(refresh.RETRY_LADDER),
        retry_jitter_pct=round(100 * refresh.RETRY_JITTER),
        button_wait_seconds=settings.refresh_min_interval_seconds,
        step_timeout_seconds=settings.refresh_step_timeout_seconds,
    )


def _outcome(step: JobStep) -> RunSource:
    """What one step did with its supplier. A step from before requests were counted proves a
    contact only by what it loaded."""
    sent = None if step.requests is None else sum(step.requests.values())
    if step.status == "skipped":
        outcome = "skipped"
    elif sent is not None:
        outcome = "contacted" if sent else "not_contacted"
    elif step.status in ("ok", "overdue") and _loaded_some(step.detail):
        outcome = "contacted"
    else:
        outcome = "unknown"
    return RunSource(
        source=step.source,
        outcome=outcome,  # type: ignore[arg-type]
        series=step.series,
        requests=sent,
        detail=step.detail,
    )


def _status(statuses: set[str]) -> str:
    return next(s for s in ("running", "failed", "interrupted", "succeeded") if s in statuses)


def _joined(sources: list[RunSource]) -> RunSource:
    """One supplier asked by two lanes of a round."""
    outcomes = {s.outcome for s in sources}
    sent = [s.requests for s in sources if s.requests is not None]
    return RunSource(
        source=sources[0].source,
        outcome=next(
            o for o in ("contacted", "unknown", "not_contacted", "skipped") if o in outcomes
        ),
        series=sum(s.series for s in sources),
        requests=sum(sent) if sent else None,
        detail="; ".join(dict.fromkeys(s.detail for s in sources if s.detail)),
    )


def _rounds(runs: list[JobRun]) -> list[RunContacts]:
    """The scheduler records each supplier it asks as a run of its own (app/jobs/lanes.py). Those
    it started together are one round, which is what a reader means by the last run."""
    rounds: dict[tuple[str, datetime], list[JobRun]] = defaultdict(list)
    for run in runs:
        together = "scheduler" if run.requested_by == "scheduler" else run.id
        rounds[(together, run.started_at)].append(run)
    out = []
    for group in rounds.values():
        sources: dict[str, list[RunSource]] = defaultdict(list)
        for run in group:
            for step in run.steps:
                if step.source != RELEASE_CHECK:
                    sources[step.source].append(_outcome(step))
        ends = [run.finished_at for run in group]
        out.append(
            RunContacts(
                id=group[0].id,
                started_at=group[0].started_at,
                finished_at=None if None in ends else max(e for e in ends if e),
                requested_by=group[0].requested_by,
                status=_status({run.status for run in group}),  # type: ignore[arg-type]
                sources=[_joined(found) for found in sources.values()],
            )
        )
    return out


def _loaded_some(detail: str) -> bool:
    """`3 of 3 series loaded` or `staged: 27 of 60 candidates loaded`."""
    first = detail.removeprefix("staged: ").split(" ", 1)[0]
    return first.isdigit() and int(first) > 0


def _contacts(runs: list[JobRun]) -> dict[str, tuple[datetime, bool, int | None]]:
    """Per supplier its last contact: when, whether that time is the step's own, and requests."""
    found: dict[str, tuple[datetime, bool, int | None]] = {}
    for run in runs:
        for step in run.steps:
            if step.source == RELEASE_CHECK or _outcome(step).outcome != "contacted":
                continue
            at = step.finished_at or run.started_at
            if step.source == STAGING:  # its suppliers are known only where requests were counted
                asked: dict[str, int | None] = {s: n for s, n in (step.requests or {}).items()}
            else:
                sent = None if step.requests is None else sum(step.requests.values())
                asked = {step.source: sent}
            for source, sent in asked.items():
                if source not in found or at > found[source][0]:
                    found[source] = (at, step.finished_at is not None, sent)
    return found


def _state(source: str, settings: Settings, blocked: dict) -> tuple[SourceState, str]:
    if notice := pauses([source]).get(source):
        return "paused", notice
    if source in blocked:
        return "blocked", blocked[source].reason
    if source not in refresh.SOURCE_COMMAND:
        return "no_command", "No command loads this source"
    key = refresh.KEY_SETTING.get(source)
    if key is not None and getattr(settings, key) is None:
        return "no_key", "No API key is configured"
    return "ready", ""


def build(session: Session, settings: Settings, today: date, now: datetime) -> RefreshTimetable:
    jobs = JobStore(session)
    running = jobs.running(timedelta(seconds=settings.refresh_run_timeout_seconds), now)
    runs = jobs.recent(RUNS_READ)
    watcher = session.get(HeartbeatRow, refresh.WATCHER)
    looked = as_utc(watcher.last_at) if watcher else None
    # The watcher works out its sleep right after this heartbeat, with this same function.
    next_look = (
        looked + timedelta(seconds=refresh.seconds_to_next_tick(session, looked))
        if looked
        else None
    )
    if running is not None:
        state, next_look = "running", None
    elif looked is None:
        state = "never"
    elif now - looked > WATCH_SILENT:
        state, next_look = "late", None
    else:
        state = "waiting"

    attempts = AttemptStore(session).all()
    asks: dict[str, list[refresh.Ask]] = defaultdict(list)
    moments = refresh.upcoming_releases(session, now)
    for s, ask in refresh.series_asks(session, today, now, attempts, moments):
        asks[s.meta.source].append(ask)
    for _market, ask in refresh.position_asks(session, today, attempts, now):
        asks["cftc"].append(ask)
    loaded: dict[str, datetime] = {}
    for s in MacroStore(session).list_series():
        if s.meta.source not in loaded or s.ingested_at > loaded[s.meta.source]:
            loaded[s.meta.source] = s.ingested_at
    contacts, blocked = _contacts(runs), BlockStore(session).all()
    gate = Throttle()
    used, refusals = gate.today(), gate.refusals()
    look = max(next_look, now) if next_look else now

    sources = []
    for source, group in asks.items():
        source_state, reason = _state(source, settings, blocked)
        asked_day, until, _ = used.get(supplier(source), (0, 0.0, None))
        refused = refusals.get(supplier(source))
        if source_state == "ready" and refused:
            source_state, reason = "blocked", f"Refused: {refused}. The owner clears this."
        ready = source_state == "ready"
        timed = sorted((a for a in group if a.at is not None), key=lambda a: a.at or now)
        days = Counter((a.at.date() - today).days for a in timed if a.at is not None)
        contact = contacts.get(source)
        sources.append(
            SourceTimetable(
                source=source,
                series=len(group),
                state=source_state,
                state_reason=reason,
                next_ask_at=timed[0].at if ready and timed else None,
                next_ask_exact=bool(timed) and timed[0].why != "scheduled",
                at_next_look=sum(a.at <= look for a in timed if a.at) if ready else 0,
                next_days=[days[i] if ready else 0 for i in range(DAYS)],
                overdue=sum(a.why == "overdue" for a in group),
                held=sum(a.why == "held" for a in group),
                last_contact_at=contact[0] if contact else None,
                last_contact_exact=contact[1] if contact else False,
                last_contact_requests=contact[2] if contact else None,
                last_loaded_at=loaded.get(source),
                limit=allowed(source),
                asked_day=asked_day,
                release_every_minutes=supplier_policy(source).release_every.total_seconds() / 60,
                resting_until=(
                    datetime.fromtimestamp(until, UTC) if until > now.timestamp() else None
                ),
            )
        )
    last = datetime.max.replace(tzinfo=UTC)
    sources.sort(key=lambda s: (s.next_ask_at or last, s.source))

    staged = staged_candidates(session)
    waiting = [s for s in staged if s.ingested_at < datetime.combine(today, time(), UTC)]
    return RefreshTimetable(
        generated_at=now,
        today=today,
        state=state,  # type: ignore[arg-type]
        last_look_at=looked,
        next_look_at=next_look,
        scheduler_outdated=watcher is not None and watcher.detail != refresh.series_list_version(),
        policy=policy(settings, now),
        sources=sources,
        staging=StagingState(
            candidates=len(staged),
            loaded_today=len(staged) - len(waiting),
            to_ask=len(
                staging_due(
                    session,
                    today,
                    asked={i: row.last_attempt_at for i, row in attempts.items()},
                    blocked=blocked,
                )
            ),
            not_loaded=dict(Counter(s.meta.source for s in waiting).most_common()),
        ),
        runs=_rounds(runs)[:RUNS_SHOWN],
        runs_read_since=runs[-1].started_at if runs else None,
    )


def checks(session: Session, settings: Settings, today: date, now: datetime) -> RefreshChecks:
    """Every served series, positioning market and trial source with its next check, from the
    functions the plan runs on."""
    attempts, blocked = AttemptStore(session).all(), BlockStore(session).all()
    moments, releases = (
        refresh.upcoming_releases(session, now),
        refresh.expected_releases(session, now),
    )

    shown: list = []  # each served series with its next release, for the publishers' notices

    def row(
        s: SeriesSummary, why: str, at: datetime | None, serves: str | None = None
    ) -> ScheduledCheck:
        state, reason = _state(s.meta.source, settings, blocked)
        if state != "ready":
            why, at = "stopped", None
        event = releases.get(serves or s.meta.id)
        tried = attempts.get(s.meta.id)
        note = None
        if event:
            _, note = schedule_status(False, event.time_source, s.meta.source, s.meta.frequency)
            if serves is None:
                shown.append((event, s.meta))
        return ScheduledCheck(
            series_id=s.meta.id,
            title=s.meta.title,
            country=s.meta.country,
            source=s.meta.source,
            staged=serves is not None,
            serves=serves or "",
            frequency=s.meta.frequency,
            last_period=s.last_period,
            why=why,  # type: ignore[arg-type]
            why_detail=reason,
            next_check_at=at,
            release_period=event.period if event else None,
            release_at=as_utc(event.release_at) if event and event.release_at else None,
            release_date=event.release_date if event else None,
            release_estimated=bool(event and event.time_source == ESTIMATED),
            release_note=note,
            last_asked_at=as_utc(tried.last_attempt_at) if tried else None,
            last_loaded_at=s.ingested_at,
        )

    found = [
        row(s, ask.why, ask.at)
        for s, ask in refresh.series_asks(session, today, now, attempts, moments)
    ]
    for market, ask in refresh.position_asks(session, today, attempts, now):
        tried = attempts.get(market)
        state, reason = _state("cftc", settings, blocked)
        ready = state == "ready"
        found.append(
            ScheduledCheck(
                series_id=market,
                title=f"Trader positioning: {market}",
                country="US",
                source="cftc",
                staged=False,
                serves="",
                frequency="Weekly",
                last_period=None,
                why=ask.why if ready else "stopped",
                why_detail=reason,
                next_check_at=ask.at if ready else None,
                release_period=None,
                release_at=None,
                release_date=ask.at.date() if ask.at and ask.why == "scheduled" else None,
                release_estimated=False,
                last_asked_at=as_utc(tried.last_attempt_at) if tried else None,
                last_loaded_at=None,
            )
        )

    asked = {i: r.last_attempt_at for i, r in attempts.items()}
    due = set(staging_due(session, today, asked=asked, blocked=blocked))
    tomorrow = datetime.combine(today + timedelta(days=1), time(), UTC)
    for s in staged_candidates(session):
        serves = CANDIDATE_BY_ID[s.meta.id].serves
        moment, tried = moments.get(serves), attempts.get(s.meta.id)
        at, why = (now if s.meta.id in due else tomorrow), "daily"
        if moment is not None:  # it is also asked beside the series it is compared with
            every = supplier_policy(CANDIDATE_BY_ID[s.meta.id].source).release_every
            beside = refresh.release_ask(moment, tried, now, every).at
            if beside is not None and beside < at:
                at, why = beside, "release"
        found.append(row(s, why, at, serves))

    # The same words the calendar puts beside the release.
    news = publisher_news(session, today, shown)
    found = [
        c.model_copy(update={"release_note": news[key]})
        if (key := c.serves or c.series_id) in news
        else c
        for c in found
    ]
    last = datetime.max.replace(tzinfo=UTC)
    found.sort(key=lambda c: (c.next_check_at or last, c.source, c.series_id))
    return RefreshChecks(generated_at=now, checks=found)
