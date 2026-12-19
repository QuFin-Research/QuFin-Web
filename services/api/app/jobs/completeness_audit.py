"""Audit of every live series for completeness and timeliness (rule 40).

For each stored series: where its history starts against the 1990 target (rule 33), where it
ends against its own release schedule (rules 1 and 3), and whether periods are missing inside it.
The audit finds candidates; it cannot know what a source still holds, so each flag is a series to
check at the producer (rule 40, points 1 and 2), not a verdict.
"""

from dataclasses import dataclass
from datetime import date
from itertools import pairwise

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.data.macro_catalog import DEFAULT_OBSERVATION_START
from app.data.match_quality import HISTORY_NOTES
from app.domain.freshness import frequency_code
from app.jobs.check_data import LAG_WINDOW, macro_status
from app.stores.macro import MacroStore

_STEP_MONTHS = {"M": 1, "Q": 3, "S": 6, "A": 12}
_MAX_GAP_DAYS = {"D": 14, "B": 28, "W": 28}  # a longer silence inside a daily/weekly series
START_SLACK_DAYS = 400  # a series starting within a year of the target counts as starting on it


@dataclass(frozen=True)
class AuditRow:
    series_id: str
    source: str
    country: str
    frequency: str
    first_period: date | None
    last_period: date | None
    periods: int
    missing_periods: int  # periods absent inside the series (monthly or slower)
    longest_gap_days: int  # daily and weekly series
    freshness: str  # "ok", or why it is not
    days_overdue: int
    flags: tuple[str, ...]
    noted: bool  # a reason is already recorded (HISTORY_NOTES)


def _holes(periods: list[date], step_months: int) -> int:
    missing = 0
    for before, after in pairwise(periods):
        months = (after.year - before.year) * 12 + after.month - before.month
        if months > step_months:
            missing += months // step_months - 1
    return missing


def audit(session: Session, today: date) -> list[AuditRow]:
    store = MacroStore(session)
    releases = store.first_releases(today - LAG_WINDOW)
    rows: list[AuditRow] = []
    for s in store.list_series():
        meta = s.meta
        periods = sorted(
            date.fromisoformat(str(p))
            for (p,) in session.execute(
                text("SELECT DISTINCT period FROM macro_observations WHERE series_id = :i"),
                {"i": meta.id},
            )
        )
        code = frequency_code(meta.frequency)
        missing = _holes(periods, _STEP_MONTHS[code]) if code in _STEP_MONTHS else 0
        gap = max(((b - a).days for a, b in pairwise(periods)), default=0)
        gap = gap if code in _MAX_GAP_DAYS else 0
        fresh = macro_status(meta, s.last_period, releases.get(meta.id, {}), today).freshness
        flags: list[str] = []
        first = periods[0] if periods else None
        if first is None or (first - DEFAULT_OBSERVATION_START).days > START_SLACK_DAYS:
            flags.append("SHORT_START")
        if not fresh.usable:
            flags.append("STALE")
        if missing:
            flags.append("HOLES")
        if gap > _MAX_GAP_DAYS.get(code, 10**9):
            flags.append("LONG_GAP")
        rows.append(
            AuditRow(
                meta.id, meta.source, meta.country or "", meta.frequency, first,
                periods[-1] if periods else None, len(periods), missing, gap,
                fresh.status, fresh.days_overdue, tuple(flags), meta.id in HISTORY_NOTES,
            )
        )  # fmt: skip
    return rows
