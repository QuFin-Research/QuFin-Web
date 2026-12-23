"""The intake record (rule 45): what the source offers, read before a series is loaded.

One row per series in `docs/intake-records.csv`. This module is pure: it reads the files and
validates a row. The probe that reads the source is `app/jobs/probe.py`; the checks that run in
the doctor and in continuous integration are `app/jobs/intake_check.py`.
"""

import csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
RECORDS = REPO_ROOT / "docs" / "intake-records.csv"
LEGACY = REPO_ROOT / "docs" / "intake-legacy-series.txt"
ENFORCED_FROM = date(2026, 12, 23)  # rule 45
DEFAULT_START = date(1990, 1, 1)  # DEFAULT_OBSERVATION_START, rule 33
MIN_SEARCHES = 3  # places searched for older data, rule 45
LICENCE_CLASSES = frozenset(
    {"open", "attribution", "commercial_api_ok", "non_commercial", "unknown"}
)
COLUMNS = (
    "series_id",
    "date_checked",
    "offered_first",
    "offered_first_in_scope",
    "offered_last",
    "frequency",
    "held_first",
    "held_last",
    "missing_periods",
    "missing_reason",
    "older_search",
    "late_reason",
    "latest_check",
    "terms",
    "one_source",
    "breaks",
)
_STEP = {"Monthly": 1, "Quarterly": 3}


@dataclass(frozen=True)
class IntakeRecord:
    series_id: str
    date_checked: str
    offered_first: str
    offered_first_in_scope: str
    offered_last: str
    frequency: str
    held_first: str
    held_last: str
    missing_periods: str
    missing_reason: str
    older_search: str
    late_reason: str
    latest_check: str
    terms: str
    one_source: str
    breaks: str

    def searches(self) -> list[str]:
        """The places searched for older data: `place => result` entries joined by ` | `."""
        return [e.strip() for e in self.older_search.split(" | ") if "=>" in e]

    @property
    def open_search(self) -> bool:
        return self.older_search.strip().upper().startswith("OPEN")


def load_records(path: Path = RECORDS) -> dict[str, IntakeRecord]:
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    return {
        r["series_id"]: IntakeRecord(**{c: (r.get(c) or "").strip() for c in COLUMNS}) for r in rows
    }


def load_legacy(path: Path = LEGACY) -> frozenset[str]:
    if not path.exists():
        return frozenset()
    return frozenset(
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    )


def months_between(a: date, b: date) -> int:
    return (b.year - a.year) * 12 + (b.month - a.month)


def missing_periods(periods: list[date], frequency: str) -> list[date]:
    """The periods absent between the first and the last, for a monthly or quarterly series."""
    step = _STEP.get(frequency)
    if step is None or len(periods) < 2:
        return []
    have = set(periods)
    out: list[date] = []
    first, last = periods[0], periods[-1]
    n = 0
    while True:
        total = first.month - 1 + n * step
        d = date(first.year + total // 12, total % 12 + 1, 1)
        if d > last:
            break
        if d not in have:
            out.append(d)
        n += 1
    return out


def _date(value: str) -> date | None:
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def record_problems(rec: IntakeRecord, has_history_note: bool) -> list[str]:
    """Why a record does not satisfy rule 45; an empty list means it does."""
    out: list[str] = []
    dates = {
        f: _date(getattr(rec, f))
        for f in ("date_checked", "offered_first", "offered_first_in_scope", "offered_last",
                  "held_first", "held_last")
    }  # fmt: skip
    for name, value in dates.items():
        if value is None:
            out.append(f"{name} is not a date")
    if out:
        return out
    first, scope, last = (
        dates["offered_first"],
        dates["offered_first_in_scope"],
        dates["offered_last"],
    )
    held_first, held_last = dates["held_first"], dates["held_last"]
    if not (first and scope and last and held_first and held_last):
        return out
    if rec.frequency not in _STEP:
        out.append("frequency is not Monthly or Quarterly")
    if not first <= scope <= last:
        out.append("offered first, first in scope and last are out of order")
    if held_first > scope:
        out.append(f"held first {held_first} is later than the source offers ({scope}): truncated")
    if held_last < last:
        out.append(f"held last {held_last} is earlier than the source offers ({last})")
    try:
        missing = int(rec.missing_periods)
    except ValueError:
        out.append("missing_periods is not a number")
        missing = 0
    if missing and (not rec.missing_reason or rec.missing_reason.upper().startswith("UNEXPLAINED")):
        out.append(f"{missing} missing periods have no reason found at the source")
    if first > DEFAULT_START:
        if not rec.late_reason:
            out.append("starts after 1990-01-01 and gives no reason (quote the source, or OPEN)")
        if not rec.open_search and len(rec.searches()) < MIN_SEARCHES:
            out.append(
                f"starts after 1990-01-01: needs {MIN_SEARCHES} searches for older data "
                "(`place => result`, separated by ` | `), or OPEN"
            )
        if not has_history_note:
            out.append("starts after 1990-01-01 and has no HISTORY_NOTES entry (rule 40.4)")
    for field_name in ("latest_check", "one_source", "breaks"):
        if not getattr(rec, field_name):
            out.append(f"{field_name} is empty")
    parts = [p.strip() for p in rec.terms.split(";")]
    if len(parts) != 3 or _date(parts[1]) is None or parts[2] not in LICENCE_CLASSES:
        out.append(
            "terms must read `address; YYYY-MM-DD; class` (class: "
            + ", ".join(sorted(LICENCE_CLASSES))
            + ")"
        )
    return out
