"""The source-health record (rule 37): per supplier, its consecutive failures, whether its breaker
is tripped (rule 28), the last successful run, the last release check and a named owner.

Computed from the job history, the supplier blocks and the release check; nothing is stored
twice. The run report and the coverage listing show it.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy.orm import Session

from app.jobs.check_data import DataCheck, check_macro
from app.stores.jobs import BlockStore, JobStore

OWNER = "QuFin owner"  # the rule book's term for the person who clears an incident (rule 26)
RUNS_READ = 60


@dataclass(frozen=True)
class SourceHealth:
    source: str
    owner: str
    consecutive_failures: int
    breaker_tripped: bool
    blocked_reason: str
    last_success: datetime | None
    release_check: str  # "n of m on schedule"
    series: int
    late: int


def source_health(
    session: Session, today: date, checks: Sequence[DataCheck] | None = None
) -> list[SourceHealth]:
    """`checks` saves a second release check when the caller has just run one."""
    if checks is None:
        checks = check_macro(session, today, compare_values=False)
    blocks = BlockStore(session).all()
    steps: dict[str, list[tuple[datetime, str]]] = {}
    for run in JobStore(session).recent(RUNS_READ):  # newest first
        for step in run.steps:
            if step.status in ("ok", "overdue", "failed", "degraded"):
                steps.setdefault(step.source, []).append(
                    (run.finished_at or run.started_at, step.status)
                )
    on_time: dict[str, list[bool]] = {}
    for check in checks:
        on_time.setdefault(check.source, []).append(check.status.freshness.usable)
    out = []
    for source in sorted(set(steps) | set(blocks) | set(on_time)):
        history = steps.get(source, [])
        failures = 0
        for _, status in history:
            if status != "failed":
                break
            failures += 1
        good = [t for t, status in history if status in ("ok", "overdue")]
        flags = on_time.get(source, [])
        block = blocks.get(source)
        out.append(
            SourceHealth(
                source=source,
                owner=OWNER,
                consecutive_failures=failures,
                breaker_tripped=block is not None,
                blocked_reason=block.reason if block else "",
                last_success=good[0] if good else None,
                release_check=f"{sum(flags)} of {len(flags)} on schedule",
                series=len(flags),
                late=len(flags) - sum(flags),
            )
        )
    return out


def format_health(rows: list[SourceHealth]) -> str:
    lines = ["source          failures  breaker  last success         release check          owner"]
    for r in rows:
        last = r.last_success.strftime("%Y-%m-%d %H:%M") if r.last_success else "never"
        breaker = "TRIPPED" if r.breaker_tripped else "ok"
        lines.append(
            f"{r.source:<15} {r.consecutive_failures:<9} {breaker:<8} {last:<20} "
            f"{r.release_check:<22} {r.owner}"
        )
    return "\n".join(lines)
