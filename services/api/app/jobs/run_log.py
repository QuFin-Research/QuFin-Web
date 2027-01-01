"""What each refresh run asked and how it went, and the alarms on it (rules 28 and 36).

A run's steps are kept with the job; each request is kept by the shared gate (`Throttle.log`) for
`LOG_KEPT`. A run older than that, or from before requests were recorded, shows its step counts
only. A request "tried again" is one whose same ask had already failed in that run.
"""

import json
from collections import Counter, defaultdict
from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Literal

from sqlalchemy.orm import Session

from app.connectors.throttle import Logged, Throttle
from app.schemas.admin import (
    JobRun,
    JobStep,
    OpsAlert,
    RunAsk,
    RunCounts,
    RunDetail,
    RunFigure,
    RunSeries,
    RunSummary,
    RunSupplier,
)
from app.stores import arrivals
from app.stores.held_loads import HeartbeatRow, beat
from app.stores.jobs import FAILED, INTERRUPTED, JobStore

# 5 minutes would ring for a third of healthy runs: a long batch paced at a supplier's limit takes
# that long (73 of the 239 runs from 29 Dec 2026 to 1 Jan 2027). 15 is past nine in ten of them.
SLOW = timedelta(minutes=15)
RETRY_SHARE = 0.10  # of a run's requests
MIN_REQUESTS = 10  # below this a single retry is over the share
LOOKBACK = timedelta(hours=24)
RECENT = 500  # runs read for the alarms and the list
ASKS_SHOWN = 500
FIGURES_SHOWN = 500
ALARMS = "run-alarms"  # the heartbeat that keeps what has already been notified
CHECK = "release check"


def trigger(run: JobRun) -> Literal["scheduler", "button"]:
    return "scheduler" if run.requested_by == "scheduler" else "button"


def _good(status: int) -> bool:
    return 200 <= status < 400


def _marked(rows: Sequence[Logged]) -> list[tuple[Logged, int, bool]]:
    """Each request with its attempt number at the same ask, and whether it was tried again."""
    seen: dict[tuple[str, str], tuple[int, bool]] = {}
    marked = []
    for row in rows:
        times, failed = seen.get((row.source, row.what), (0, False))
        marked.append((row, times + 1, failed))
        seen[(row.source, row.what)] = (times + 1, not _good(row.status))
    return marked


def _counts(rows: Sequence[Logged]) -> RunCounts:
    marked = _marked(rows)
    return RunCounts(
        requests=len(rows),
        different=len({(r.source, r.what) for r in rows}),
        failed_requests=sum(not _good(r.status) for r in rows),
        retries=sum(again for *_, again in marked),
    )


def _figures(steps: Sequence[JobStep]) -> int | None:
    """Each step counts all its supplier's figures in the run so far, so the largest is the sum."""
    per: dict[str, int] = {}
    for s in steps:
        if s.figures is not None:
            per[s.source] = max(s.figures, per.get(s.source, 0))
    return sum(per.values()) if per else None


def _summary(run: JobRun, rows: Sequence[Logged]) -> RunSummary:
    steps = [s for s in run.steps if s.source != CHECK]
    end = run.finished_at
    if rows:
        counts = _counts(rows)
    else:  # what the steps counted; nothing else is known
        sent = [sum(s.requests.values()) for s in run.steps if s.requests is not None]
        counts = RunCounts(requests=sum(sent) if sent else None)
    return RunSummary(
        id=run.id,
        trigger=trigger(run),
        requested_by=run.requested_by,
        status=run.status,
        started_at=run.started_at,
        finished_at=end,
        seconds=(end - run.started_at).total_seconds() if end else None,
        suppliers=sorted({s.source for s in steps}),
        series=sum(s.series for s in steps),
        figures=_figures(steps),
        failed_steps=sum(s.status in ("failed", "degraded") for s in run.steps),
        steps=len(run.steps),
        **counts.model_dump(),
    )


def _by_run(rows: Sequence[Logged]) -> dict[str, list[Logged]]:
    found: dict[str, list[Logged]] = defaultdict(list)
    for row in rows:
        if row.run:
            found[row.run].append(row)
    return found


def summaries(runs: Sequence[JobRun]) -> list[RunSummary]:
    since = min((r.started_at for r in runs), default=None)
    rows = _by_run(Throttle().log(since.timestamp())) if since else {}
    return [_summary(run, rows.get(run.id, [])) for run in runs]


def _percentile(values: Sequence[float], share: float) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    return round(1000 * ordered[min(len(ordered) - 1, int(share * len(ordered)))])


def detail(session: Session, run: JobRun, supplier: str | None = None) -> RunDetail:
    """One run by supplier. The requests listed are all of `supplier`'s, or without one those
    that failed or were asked more than once."""
    rows = Throttle().log(run.started_at.timestamp(), run=run.id)
    by_supplier: dict[str, list[Logged]] = defaultdict(list)
    for row in rows:
        by_supplier[row.source].append(row)
    suppliers = []
    for source in sorted({*by_supplier, *(s.source for s in run.steps if s.source != CHECK)}):
        steps = [s for s in run.steps if s.source == source]
        asked = by_supplier.get(source, [])
        took = [r.took for r in asked if r.took is not None]
        counted = _counts(asked)
        if not asked:
            sent = [sum(s.requests.values()) for s in steps if s.requests is not None]
            counted = RunCounts(requests=sum(sent) if sent else None)
        suppliers.append(
            RunSupplier(
                source=source,
                series=sum(s.series for s in steps),
                status=", ".join(sorted({s.status for s in steps})),
                detail=" | ".join(s.detail for s in steps if s.detail),
                p50_ms=_percentile(took, 0.5),
                p95_ms=_percentile(took, 0.95),
                **counted.model_dump(),
            )
        )
    repeated = {(r.source, r.what) for r, attempt, _ in _marked(rows) if attempt > 1}
    asks = [
        RunAsk(
            at=datetime.fromtimestamp(r.at, run.started_at.tzinfo),
            source=r.source,
            what=r.what,
            status=r.status,
            ms=None if r.took is None else round(1000 * r.took),
            attempt=attempt,
        )
        for r, attempt, _ in _marked(rows)
        if (
            r.source == supplier
            if supplier
            else not _good(r.status) or (r.source, r.what) in repeated
        )
    ]
    source_of = {i: s.source for s in run.steps if s.source != CHECK for i in s.series_ids}
    brought = arrivals.of_run(session, run.id)
    count = Counter(a.series_id for a in brought)
    series = [
        RunSeries(
            source=source_of[series_id],
            series_id=series_id,
            title=title,
            latest_period=period,
            latest_value=value,
            figures=count[series_id],
        )
        for series_id, title, period, value in arrivals.held_now(session, source_of)
    ]
    figures = [
        RunFigure(
            source=a.source, series_id=a.series_id, period=a.period, before=a.before, value=a.value
        )
        for a in brought
    ]
    return RunDetail(
        series=sorted(series, key=lambda s: (-s.figures, s.source, s.series_id)),
        figures=figures[:FIGURES_SHOWN],
        figures_left_out=max(0, len(figures) - FIGURES_SHOWN),
        run=_summary(run, rows),
        suppliers=suppliers,
        asks=sorted(asks, key=lambda a: (a.source, a.what, a.at))[:ASKS_SHOWN],
        asks_left_out=max(0, len(asks) - ASKS_SHOWN),
    )


def _recent(session: Session, now: datetime) -> list[RunSummary]:
    runs = [r for r in JobStore(session).recent(RECENT) if now - r.started_at <= LOOKBACK]
    return summaries(runs)


def _trouble(run: RunSummary) -> list[str]:
    """What is wrong with one run, if anything: failed, slow, retrying."""
    found = []
    if run.status in (FAILED, INTERRUPTED):
        found.append("failed")
    elif run.seconds is not None and run.seconds > SLOW.total_seconds():
        found.append("slow")
    requests = run.requests or 0
    if requests >= MIN_REQUESTS and (run.retries or 0) > RETRY_SHARE * requests:
        found.append("retrying")
    return found


_TITLES = {
    "failed": "failed",
    "slow": f"took over {int(SLOW.total_seconds() // 60)} minutes",
    "retrying": f"tried again more than {RETRY_SHARE:.0%} of requests",
}


def _sentence(kind: str, runs: Sequence[RunSummary]) -> tuple[str, str]:
    names = ", ".join(sorted({s for r in runs for s in r.suppliers}))
    many = f"{len(runs)} refresh runs" if len(runs) > 1 else "A refresh run"
    return f"{many} {_TITLES[kind]}", f"In the last 24 hours. Sources: {names or 'none'}."


def alerts(session: Session, now: datetime, skip_failed: bool = False) -> list[OpsAlert]:
    """One alarm per kind of trouble among the last day's runs. `skip_failed`: the newest run's
    failure is already its own alarm."""
    kinds: dict[str, list[RunSummary]] = defaultdict(list)
    for run in _recent(session, now):
        for kind in _trouble(run):
            kinds[kind].append(run)
    found = []
    for kind, runs in kinds.items():
        if kind == "failed" and skip_failed and len(runs) == 1:
            continue
        title, said = _sentence(kind, runs)
        level: Literal["error", "warning"] = "error" if kind == "failed" else "warning"
        found.append(OpsAlert(level=level, title=title, detail=said))
    return found


def newly(session: Session, now: datetime) -> list[str]:
    """Troubles not yet notified, for the desktop notification. The first look only records."""
    row = session.get(HeartbeatRow, ALARMS)
    told = set(json.loads(row.detail or "[]")) if row else set()
    kinds: dict[str, list[RunSummary]] = defaultdict(list)
    keys = []
    for run in _recent(session, now):
        if run.status == "running":
            continue
        for kind in _trouble(run):
            keys.append(f"{run.id}:{kind}")
            if keys[-1] not in told:
                kinds[kind].append(run)
    beat(session, ALARMS, json.dumps(keys))
    if row is None:
        return []
    return [_sentence(kind, runs)[0] for kind, runs in kinds.items()]
