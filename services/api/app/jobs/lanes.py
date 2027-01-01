"""The watcher's lanes: each supplier is asked on its own, so one that hangs or retries delays
nobody else. A supplier has a release lane, for series at their release moment, and a routine lane
for the rest. Nothing here waits for a lane: a tick starts what is free and returns.

Before this, one run asked every supplier in turn and slept out each retry, so a supplier that was
down held every later release for up to 90 minutes.
"""

import threading
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

from sqlalchemy.orm import Session, sessionmaker

from app.connectors.policy import supplier
from app.core.config import Settings
from app.data.candidates import CANDIDATE_BY_ID
from app.jobs import refresh
from app.schemas.admin import JobStep
from app.stores.held_loads import beat
from app.stores.jobs import FAILED, SUCCEEDED, BlockStore, JobStore

# The panel's button: tries per supplier, the waits between them, and no retry later than this.
RETRY_WAITS = (5, 15)
RETRY_WITHIN = 30.0
AT_ONCE = 8  # suppliers loading at the same time, so they do not queue on the database

RELEASE_STEP_TIMEOUT = 300  # seconds: a release step that runs longer is stopped and tried again
# The release check reads every series, so it runs when the lanes are quiet, or this often.
CHECK_AT_LEAST = timedelta(minutes=30)

Lane = tuple[str, bool]  # supplier, and whether it is the release lane


def execute_by_supplier(
    run_id: str,
    factory: sessionmaker[Session],
    steps: Sequence[refresh.Step],
    executor: refresh.Executor,
    step_timeout: int,
    *,
    skip: Mapping[str, str],
    last_success: Mapping[str, datetime],
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    """The panel button's run: a lane per supplier, so one that is down costs only itself. A
    supplier gets `TRIES` tries within `RETRY_WITHIN` seconds, then it is recorded as failed and
    the run ends without it. `skip` names suppliers not to ask at all, with the reason. Never
    raises: a run that cannot finish is recorded as failed."""
    progress = refresh.summarize_steps(steps)
    lock = threading.Lock()  # one writer of the run's row at a time
    slots = threading.Semaphore(AT_ONCE)
    crashed: list[Exception] = []

    def put(i: int, **update: object) -> None:
        with lock, factory() as session:
            progress[i] = progress[i].model_copy(update=update)
            JobStore(session).set_steps(run_id, progress)

    def attempt(i: int) -> refresh.StepResult:
        with slots:
            put(i, status="running", started_at=progress[i].started_at or datetime.now(UTC))
            result = executor(replace(steps[i], run_id=run_id), step_timeout)
        sent = progress[i].requests
        if result.requests is not None:  # a retry adds to what the first try sent
            sent = dict(Counter(sent or {}) + Counter(result.requests))
        put(
            i,
            status=result.status,
            detail=result.detail,
            finished_at=datetime.now(UTC),
            requests=sent,
        )
        return result

    def lane(source: str, indexes: list[int]) -> None:
        down = ""
        try:
            for i in indexes:
                if reason := skip.get(source) or skip.get(supplier(source)) or down:
                    put(i, status="skipped", detail=reason)
                    continue
                began = time.monotonic()
                result = attempt(i)
                for wait in RETRY_WAITS:
                    spent = time.monotonic() - began
                    if not refresh.transient(result) or spent + wait > RETRY_WITHIN:
                        break
                    put(i, status="running", detail=f"trying again in {wait} s")
                    sleep(wait)
                    result = attempt(i)
                if refresh.refused(result):  # rule 28: until the owner clears it
                    with lock, factory() as session:
                        BlockStore(session).block(source, result.detail)
                    down = "the supplier refused; not asked again"
                elif refresh.transient(result):
                    put(i, status="degraded", detail=f"gave up; {result.detail}")
                    down = f"not asked: {source} had just failed"
        except Exception as exc:
            crashed.append(exc)

    try:
        suppliers: dict[str, list[int]] = defaultdict(list)
        checks = []
        for i, step in enumerate(steps):
            if step.command == refresh.CHECK_COMMAND:
                checks.append(i)
            elif not step.skip_reason:
                suppliers[step.source].append(i)
        threads = [
            threading.Thread(target=lane, args=item, daemon=True) for item in suppliers.items()
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        if crashed:
            raise crashed[0]
        for i in checks:
            if not steps[i].skip_reason:
                attempt(i)
        error = _outcome(progress, last_success)
        broken = any(s.status in ("failed", "degraded") for s in progress)
        with factory() as session:
            status = FAILED if broken else SUCCEEDED
            JobStore(session).finish(run_id, status, error, datetime.now(UTC))
            beat(session, refresh.HEARTBEAT)  # rule 36
    except Exception as exc:
        with factory() as session:
            JobStore(session).finish(run_id, FAILED, f"{type(exc).__name__}: {exc}"[:300])


def _outcome(progress: Sequence[JobStep], last_success: Mapping[str, datetime]) -> str | None:
    """In words, what did not refresh; None when every supplier did."""
    by_supplier: dict[str, list[JobStep]] = defaultdict(list)
    for step in progress:
        if step.source != "release check":
            by_supplier[step.source].append(step)
    failed, skipped = [], []
    for source, done in by_supplier.items():
        if any(s.status in ("failed", "degraded") for s in done):
            when = last_success.get(source)
            last = f"last success {when:%d %b %H:%M} UTC" if when else "never loaded"
            failed.append(f"{source} failed ({last})")
        elif any(s.status == "skipped" for s in done):
            skipped.append(f"{source} skipped ({done[-1].detail})")
    check_failed = any(s.source == "release check" and s.status == "failed" for s in progress)
    if not (failed or skipped or check_failed):
        return None
    refreshed = len(by_supplier) - len(failed) - len(skipped)
    parts = [f"{refreshed} of {len(by_supplier)} suppliers refreshed", *failed, *skipped]
    if check_failed:
        parts.append("the release check failed")
    return "; ".join(parts)


def split(steps: list[refresh.Step], at_release: set[str]) -> dict[Lane, list[refresh.Step]]:
    """The plan's steps by lane. The release check is not one supplier's and is left out."""
    lanes: dict[Lane, list[refresh.Step]] = defaultdict(list)
    for step in steps:
        if step.skip_reason or step.command == refresh.CHECK_COMMAND:
            continue
        parts: dict[Lane, list[str]] = defaultdict(list)
        for series_id in step.series_ids:
            if step.command == refresh.STAGING_COMMAND:
                candidate = CANDIDATE_BY_ID[series_id]
                lane = (candidate.source, candidate.serves in at_release)
            else:
                lane = (step.source, series_id in at_release)
            parts[lane].append(series_id)
        for lane, ids in parts.items():
            lanes[lane].append(replace(step, series_ids=tuple(ids)))
    return dict(lanes)


class Lanes:
    def __init__(
        self,
        factory: sessionmaker[Session],
        settings: Settings,
        executor: refresh.Executor = refresh.subprocess_executor,
        after: Callable[[], None] = lambda: None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.factory, self.settings, self.executor = factory, settings, executor
        self.after, self.sleep = after, sleep
        self.running: dict[Lane, threading.Thread] = {}
        self.unchecked = False  # something was loaded since the last release check
        self.checked_at: datetime | None = None
        self.checking: threading.Thread | None = None

    def busy(self) -> set[Lane]:
        self.running = {lane: t for lane, t in self.running.items() if t.is_alive()}
        return set(self.running)

    def tick(self, today: date, now: datetime) -> list[Lane]:
        """Start every free lane that has something due. Returns the lanes started."""
        busy = self.busy()
        with self.factory() as session:
            steps = refresh.plan(session, self.settings, today, now=now)
            moments = refresh.upcoming_releases(session, now)
            at_release = {i for i, at in moments.items() if at <= now}
            stale = timedelta(seconds=self.settings.refresh_run_timeout_seconds)
            pressed = JobStore(session).asked_by_others("scheduler", stale, now)
            started = []
            # Release lanes first: they are the ones with a deadline.
            for lane, todo in sorted(split(steps, at_release).items(), key=lambda i: not i[0][1]):
                # still being asked, here or by the button: never twice at once (rule 28)
                if lane in busy or lane[0] in pressed:
                    continue
                refresh.record_attempts(session, todo, now)
                jobs = JobStore(session)
                run = jobs.start(refresh.JOB, "scheduler", now)
                jobs.set_steps(run.id, refresh.summarize_steps(todo))
                thread = threading.Thread(
                    target=self._run, args=(run.id, todo, lane[1]), daemon=True
                )
                self.running[lane] = thread
                thread.start()
                started.append(lane)
        self._check(now)
        return started

    def _run(self, run_id: str, steps: list[refresh.Step], release: bool) -> None:
        timeout = self.settings.refresh_step_timeout_seconds
        refresh.execute(
            run_id,
            self.factory,
            steps,
            self.executor,
            step_timeout=min(timeout, RELEASE_STEP_TIMEOUT) if release else timeout,
            sleep=self.sleep,
            budget_seconds=self.settings.refresh_run_timeout_seconds * 0.9,
        )
        self.unchecked = True

    def _check(self, now: datetime) -> None:
        if not self.unchecked or (self.checking and self.checking.is_alive()):
            return
        overdue = self.checked_at is None or now - self.checked_at >= CHECK_AT_LEAST
        if self.busy() and not overdue:
            return
        self.unchecked, self.checked_at = False, now
        self.checking = threading.Thread(target=self.after, daemon=True)
        self.checking.start()

    def join(self, timeout: float | None = None) -> None:
        for thread in [*self.running.values(), *([self.checking] if self.checking else [])]:
            thread.join(timeout)
