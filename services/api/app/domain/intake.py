"""The intake record (rule 45): what the source offers, read before a series is loaded.

One row per series in `docs/intake-records.csv`. This module is pure: it reads the files and
validates a row. The probe that reads the source is `app/jobs/probe.py`; the checks that run in
the doctor and in continuous integration are `app/jobs/intake_check.py`.
"""

import csv
import hashlib
import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from itertools import pairwise
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
RECORDS = REPO_ROOT / "docs" / "intake-records.csv"
LEGACY = REPO_ROOT / "docs" / "intake-legacy-series.txt"
# Holes already known and explained, one missing period a row: any other hole is new.
KNOWN_HOLES = REPO_ROOT / "docs" / "known-holes.csv"
KNOWN_JUMPS = REPO_ROOT / "docs" / "known-jumps.csv"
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
_STEP = {"Monthly": 1, "Quarterly": 3, "Annual": 12}
_LONGEST_GAP = {"Daily": 5, "Weekly": 10}  # days between periods before one counts as missing
# The exempt list is closed (rule 45): it holds the series that existed on 23 Dec 2026, and any
# edit to it fails. A series leaves the exemption by getting its record, not by leaving the list.
LEGACY_SHA256 = "d574626ce57a6af23157fcdd0ae0920e2aec7e3106f7b6093aec54bb9b15b7dd"
MIN_WORDS = 3  # a reason, a search result or a check says something
_VAGUE = re.compile(
    r"^(unknown|unexplained|n/?a|none|not known|not available|tbd|todo|see source|no reason)\b",
    re.IGNORECASE,
)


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


def save_records(changed: Mapping[str, IntakeRecord], path: Path = RECORDS) -> None:
    """Write these records into the file, in place or at the end; the others stay as they are."""
    merged = {**load_records(path), **changed}
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\r\n")
        writer.writeheader()
        writer.writerows(asdict(rec) for rec in merged.values())


def load_known_holes(today: date, path: Path = KNOWN_HOLES) -> dict[str, set[date]]:
    """Findings already looked into, by series: holes, or jumps with their own list. A row past its
    `review_after` date no longer counts, so a reason is looked at again; a blank date stands."""
    found: dict[str, set[date]] = {}
    if path.exists():
        with path.open(encoding="utf-8", newline="") as file:
            for row in csv.DictReader(file):
                until = row.get("review_after")
                if not until or date.fromisoformat(until) >= today:
                    period = date.fromisoformat(row["period"])
                    found.setdefault(row["series_id"], set()).add(period)
    return found


def load_legacy(path: Path = LEGACY) -> frozenset[str]:
    if not path.exists():
        return frozenset()
    return frozenset(
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    )


def legacy_intact(path: Path = LEGACY) -> bool:
    ids = "\n".join(sorted(load_legacy(path)))
    return hashlib.sha256(ids.encode()).hexdigest() == LEGACY_SHA256


def exempt_series() -> frozenset[str]:
    """The older series that still have no record. If the list was edited, nothing is exempt."""
    return load_legacy() - load_records().keys() if legacy_intact() else frozenset()


def vague(text: str) -> bool:
    """Too little to be checked by someone else: a stock phrase, or fewer than three words."""
    return bool(_VAGUE.match(text.strip())) or len(text.split()) < MIN_WORDS


def months_between(a: date, b: date) -> int:
    return (b.year - a.year) * 12 + (b.month - a.month)


def missing_periods(periods: list[date], frequency: str) -> list[date]:
    """The periods absent between the first and the last. For daily and weekly series, whose
    calendars have holidays, the start of each gap longer than usual."""
    longest = _LONGEST_GAP.get(frequency)
    if longest is not None:
        return [a + timedelta(days=1) for a, b in pairwise(periods) if (b - a).days > longest]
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


def _search_problem(rec: IntakeRecord) -> str | None:
    """Three different places, each with a result someone else could check."""
    places = set()
    for entry in rec.searches():
        place, result = (part.strip() for part in entry.split("=>", 1))
        if len(place) >= 5 and len(result.split()) >= MIN_WORDS:
            places.add(place.lower())
    if len(places) >= MIN_SEARCHES:
        return None
    return (
        f"starts after 1990-01-01: needs {MIN_SEARCHES} searches for older data in different "
        "places, each with its result (`place => result`, separated by ` | `), or OPEN"
    )


def record_problems(
    rec: IntakeRecord, has_history_note: bool, today: date, held: bool = True
) -> list[str]:
    """Why a record does not satisfy rule 45; an empty list means it does. Before the first load
    nothing is held yet, so `held=False` leaves those fields out."""
    out: list[str] = []
    dates = {
        f: _date(getattr(rec, f))
        for f in ("date_checked", "offered_first", "offered_first_in_scope", "offered_last")
        + (("held_first", "held_last") if held else ())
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
    held_first, held_last = dates.get("held_first"), dates.get("held_last")
    checked = dates["date_checked"]
    if not (first and scope and last and checked):
        return out
    if checked > today:
        out.append(f"date_checked {checked} is in the future")
    if last > checked:
        out.append(f"offered last {last} is later than the day it was checked")
    if rec.frequency not in _STEP and rec.frequency not in _LONGEST_GAP:
        out.append("frequency is not Daily, Weekly, Monthly, Quarterly or Annual")
    if not first <= scope <= last:
        out.append("offered first, first in scope and last are out of order")
    if held_first and held_first > scope:
        out.append(f"held first {held_first} is later than the source offers ({scope}): truncated")
    if held_last and held_last < last:
        out.append(f"held last {held_last} is earlier than the source offers ({last})")
    try:
        missing = int(rec.missing_periods)
    except ValueError:
        out.append("missing_periods is not a number")
        missing = 0
    if missing and vague(rec.missing_reason):
        out.append(f"{missing} missing periods have no reason found at the source")
    if first > DEFAULT_START:
        if not rec.late_reason.startswith("OPEN") and vague(rec.late_reason):
            out.append("starts after 1990-01-01 and gives no reason (quote the source, or OPEN)")
        if rec.open_search:
            if vague(rec.older_search[4:].strip(" :")):
                out.append("OPEN must say what was not found or not read")
        elif problem := _search_problem(rec):
            out.append(problem)
        if not has_history_note:
            out.append("starts after 1990-01-01 and has no HISTORY_NOTES entry (rule 40.4)")
    for field_name in ("latest_check", "one_source", "breaks"):
        value = getattr(rec, field_name)
        if len(value.split()) < 2:
            out.append(f"{field_name} is {'too short to check' if value else 'empty'}")
    parts = [p.strip() for p in rec.terms.split(";")]
    read_on = _date(parts[1]) if len(parts) == 3 else None
    if read_on is not None and read_on > today:
        out.append(f"terms read on {read_on}, in the future")
    if read_on is None or not parts[0].startswith("http") or parts[2] not in LICENCE_CLASSES:
        out.append(
            "terms must read `address; YYYY-MM-DD; class` (class: "
            + ", ".join(sorted(LICENCE_CLASSES))
            + ")"
        )
    return out
