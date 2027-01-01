"""Admin and data-scientist endpoints: coverage, scorecard freshness and the data refresh button.

Everything here needs a signed-in user with the `admin` or `data_scientist` role (set with
`QUFIN_ADMIN_EMAILS` and `QUFIN_DATA_SCIENTIST_EMAILS`, see `core/auth.py`). Starting a refresh is
admin-only: it makes requests to outside sources, so it is limited to one run at a time and one
per `refresh_min_interval_seconds`.
"""

import threading
import time
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy.orm import sessionmaker

from app.connectors.throttle import Throttle, paused_text
from app.core.auth import Admin, AppSettings, DbSession, Staff
from app.core.clock import Today
from app.jobs import (
    admin_status,
    coverage_matrix,
    lanes,
    ops_alerts,
    refresh,
    run_log,
    timetable,
)
from app.schemas.admin import (
    AdminStatus,
    CoverageSummary,
    JobRun,
    RefreshChecks,
    RefreshRequest,
    RefreshTimetable,
    RunDetail,
    RunSummary,
)
from app.stores.db import as_utc
from app.stores.jobs import JobStore
from app.stores.macro import MacroStore

router = APIRouter(prefix="/v1/admin", tags=["admin"])
SCHEDULER = (
    "scheduler"  # the background refresh: it neither blocks the button nor counts as a press
)
SHOW_PRESS_FOR = timedelta(hours=1)  # the panel keeps showing what the last press did


def _next_allowed(jobs: JobStore, settings: AppSettings, now: datetime) -> datetime | None:
    pressed = jobs.last_run(refresh.JOB, besides=SCHEDULER)
    if pressed is None or settings.refresh_min_interval_seconds == 0:
        return None
    last = as_utc(pressed.started_at)
    allowed = last + timedelta(seconds=settings.refresh_min_interval_seconds)
    return allowed if allowed > now else None


def _not_to_ask(jobs: JobStore, stale: timedelta, now: datetime) -> dict[str, str]:
    """Per supplier a press leaves alone, the reason said on the run."""
    gate = Throttle()
    skip = {
        source: f"resting until {datetime.fromtimestamp(until, UTC):%H:%M} UTC after failures"
        for source, (_, until, _) in gate.today().items()
        if until > now.timestamp()
    }
    skip |= {source: "refused; the owner must clear it" for source in gate.refusals()}
    skip |= {name: paused_text(*noted) for name, noted in gate.paused().items()}
    busy = jobs.asked_by_others("", stale, now)
    return skip | {source: "the background refresh is asking it now" for source in busy}


@router.get("/coverage", response_model=CoverageSummary)
def get_coverage(_user: Staff, session: DbSession, today: Today) -> CoverageSummary:
    """Countries and indicators missing, from the stored series (see docs: coverage matrix)."""
    return admin_status.coverage_summary(session, today)


@router.get("/status", response_model=AdminStatus)
def get_status(
    _user: Staff, session: DbSession, today: Today, settings: AppSettings
) -> AdminStatus:
    """Shown at sign-in and beside the scorecard: coverage headline, whether the scorecard is
    being kept up to date, and the last refresh run."""
    now = datetime.now(UTC)
    jobs = JobStore(session)
    stale = timedelta(seconds=settings.refresh_run_timeout_seconds)
    running = jobs.running(stale, now, besides=SCHEDULER)
    pressed = jobs.last_run(refresh.JOB, besides=SCHEDULER)
    if pressed and now - as_utc(pressed.started_at) > SHOW_PRESS_FOR:
        pressed = None
    last = running or pressed or next(iter(jobs.recent(1)), None)
    return AdminStatus(
        scorecard=admin_status.scorecard_status(session, today, last, now),
        coverage=admin_status.coverage_headline(session, coverage_matrix.build(session, today)),
        last_run=last,
        running=running is not None,
        next_refresh_allowed_at=_next_allowed(jobs, settings, now),
        alerts=ops_alerts.alerts(session, last, now),
    )


@router.get("/timetable", response_model=RefreshTimetable)
def get_timetable(
    _user: Staff, session: DbSession, today: Today, settings: AppSettings
) -> RefreshTimetable:
    """How the refresh works, when it looks next, and for each supplier when it is asked next and
    when it was really contacted. Reads the database only."""
    return timetable.build(session, settings, today, datetime.now(UTC))


@router.get("/timetable/checks", response_model=RefreshChecks)
def get_timetable_checks(
    _user: Staff, session: DbSession, today: Today, settings: AppSettings
) -> RefreshChecks:
    """Every series and every trial source with its next check and next release, the next one
    first. Reads the database only."""
    return timetable.checks(session, settings, today, datetime.now(UTC))


@router.get("/runs", response_model=list[RunSummary])
def list_runs(
    _user: Staff,
    session: DbSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    status: str | None = None,
    trigger: str | None = None,
    supplier: str | None = None,
) -> list[RunSummary]:
    """The latest refresh runs with what each one sent (kept 30 days), newest first."""
    runs = [
        r
        for r in JobStore(session).recent(run_log.RECENT)
        if (status is None or r.status == status)
        and (trigger is None or run_log.trigger(r) == trigger)
        and (supplier is None or any(s.source == supplier for s in r.steps))
    ]
    return run_log.summaries(runs[:limit])


@router.get("/runs/{run_id}", response_model=RunDetail)
def get_run(
    _user: Staff, session: DbSession, run_id: str, supplier: str | None = None
) -> RunDetail:
    """One run by supplier, with the requests that failed or repeated, or all of `supplier`'s."""
    run = JobStore(session).get(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Unknown run")
    return run_log.detail(session, run, supplier)


@router.get("/jobs", response_model=list[JobRun])
def list_jobs(
    _user: Staff, session: DbSession, limit: Annotated[int, Query(ge=1, le=50)] = 10
) -> list[JobRun]:
    return JobStore(session).recent(limit)


@router.get("/jobs/{run_id}", response_model=JobRun)
def get_job(_user: Staff, session: DbSession, run_id: str) -> JobRun:
    run = JobStore(session).get(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Unknown run")
    return run


@router.post("/jobs/refresh", response_model=JobRun, status_code=202)
def start_refresh(
    _body: RefreshRequest,
    request: Request,
    user: Admin,
    session: DbSession,
    today: Today,
    settings: AppSettings,
) -> JobRun:
    """Load what the sources have published since, for the series that are due. Returns at
    once; poll `/v1/admin/jobs/{id}`. One run at a time, and not more often than the interval."""
    now = datetime.now(UTC)
    jobs = JobStore(session)
    stale = timedelta(seconds=settings.refresh_run_timeout_seconds)
    if jobs.running(stale, now, besides=SCHEDULER) is not None:
        raise HTTPException(status_code=409, detail="A refresh is already running")
    if (allowed := _next_allowed(jobs, settings, now)) is not None:
        wait = int((allowed - now).total_seconds()) + 1
        raise HTTPException(
            status_code=429,
            detail=f"The last refresh started recently; try again in {wait} s",
            headers={"Retry-After": str(wait)},
        )
    steps = refresh.plan(session, settings, today, now=now, force=True)  # the button: no back-off
    # Not asked by a press: a supplier resting after failures, one that refused, and one the
    # background refresh is asking right now (rule 28).
    skip = _not_to_ask(jobs, stale, now)
    last_success = MacroStore(session).last_loaded()
    refresh.record_attempts(session, steps, now)
    run = jobs.start(refresh.JOB, user.email, now)
    jobs.set_steps(run.id, refresh.summarize_steps(steps))
    factory = sessionmaker(session.get_bind(), expire_on_commit=False)
    executor = getattr(request.app.state, "refresh_executor", refresh.subprocess_executor)
    sleep = getattr(request.app.state, "refresh_sleep", time.sleep)

    def work() -> None:
        lanes.execute_by_supplier(
            run.id,
            factory,
            steps,
            executor,
            settings.refresh_step_timeout_seconds,
            skip=skip,
            last_success=last_success,
            sleep=sleep,
        )

    if getattr(request.app.state, "refresh_inline", False):
        work()  # tests: run in the request, no thread
    else:
        threading.Thread(target=work, daemon=True).start()
    return jobs.get(run.id) or run
