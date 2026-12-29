"""The refresh timetable shown on the Data health page: when each supplier is asked next, when it
was last really contacted, and what each recent run did.

Nothing here is typed in: the waits are the constants `app/jobs/refresh.py` runs on, the next asks
come from the same functions its plan uses, and the contacts come from the run records.
"""

from collections import Counter, defaultdict
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.jobs import refresh
from app.jobs.ingest_staged import staged_candidates, staging_due
from app.jobs.ops_alerts import WATCH_SILENT
from app.schemas.admin import (
    AskTier,
    JobRun,
    JobStep,
    RefreshPolicy,
    RefreshTimetable,
    RunContacts,
    RunSource,
    SourceState,
    SourceTimetable,
    StagingState,
)
from app.stores.db import as_utc
from app.stores.held_loads import HeartbeatRow
from app.stores.jobs import AttemptStore, BlockStore, JobStore
from app.stores.macro import MacroStore

RUNS_READ = 500  # how far back a contact is looked for
RUNS_SHOWN = 12
DAYS = 7
STAGING = "staging"
RELEASE_CHECK = "release check"


def policy(settings: Settings) -> RefreshPolicy:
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
    look = max(next_look, now) if next_look else now

    sources = []
    for source, group in asks.items():
        source_state, reason = _state(source, settings, blocked)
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
        policy=policy(settings),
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
        runs=[
            RunContacts(
                id=run.id,
                started_at=run.started_at,
                finished_at=run.finished_at,
                requested_by=run.requested_by,
                status=run.status,
                sources=[_outcome(s) for s in run.steps if s.source != RELEASE_CHECK],
            )
            for run in runs[:RUNS_SHOWN]
        ],
        runs_read_since=runs[-1].started_at if runs else None,
    )
