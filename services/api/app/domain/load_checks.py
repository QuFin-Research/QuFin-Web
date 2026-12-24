"""Checks on a load before it is written (rule 41): is this still the same series, whole and sane?

A load compares what the source just returned with what is stored. Nothing here changes a value:
a problem holds the whole load for a person to review, and the last good data stays as it was.
The thresholds were set on the store's own revision history (`docs/assumptions-register.md`), so
that ordinary revisions pass and a change of unit, base, table or coverage does not.
"""

import math
from collections.abc import Mapping
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date
from itertools import pairwise
from statistics import median, pstdev

# A load asked for from this date (`--start`): older stored periods are not expected back.
REQUESTED_START: ContextVar[date] = ContextVar("requested_start", default=date(1990, 1, 1))

MIN_OVERLAP = 12  # periods in common before revisions are judged
VANISHED_SHARE = 0.05  # stored periods the source no longer returns
CHANGED_SHARE = 0.5  # share of common periods that must move for a mass revision
CHANGED_SIZE = 0.25  # how far each moves, against its own size or the series' spread
UNIT_RATIO = 5.0  # typical new/old ratio that means another unit
REBASE_SHIFT = 0.005  # constant ratio away from 1: a new base year
REBASE_SPREAD = 0.002  # how constant that ratio is
OUTLIER_RATIO = 20.0  # a new value against the largest or smallest ever stored
# Typical days between the latest periods, by frequency label.
SPACING = {
    "Daily": (1, 5),
    "Weekly": (6, 8),
    "Monthly": (28, 31),
    "Quarterly": (89, 92),
    "Annual": (365, 366),
}

Values = Mapping[date, float | None]


# Problems of the load alone: accepting them accepts the kind. The others compare it with what is
# stored, and are judged again against the accepted values.
OF_THE_LOAD_ALONE = frozenset({"future period", "frequency"})


class LoadHeld(Exception):  # noqa: N818 - a load held for review, not an error of the source
    """The load was not written: it waits for review, and the stored series is unchanged."""


@dataclass(frozen=True)
class LoadProblem:
    kind: str
    detail: str


def _clean(values: Values) -> dict[date, float]:
    return {p: v for p, v in values.items() if v is not None}


def _spacing(incoming: Mapping[date, float], frequency: str) -> LoadProblem | None:
    label = next((k for k in SPACING if frequency.startswith(k)), None)
    periods = sorted(incoming)[-13:]
    if label is None or len(periods) < 5:
        return None
    typical = median((b - a).days for a, b in pairwise(periods))
    low, high = SPACING[label]
    if low <= typical <= high:
        return None
    return LoadProblem(
        "frequency", f"labelled {frequency}, but the latest periods are {typical:g} days apart"
    )


def _coverage(
    incoming: Mapping[date, float], stored: Mapping[date, float], since: date
) -> list[LoadProblem]:
    if not incoming:
        return [LoadProblem("coverage", f"no values returned; {len(stored)} periods are stored")]
    out = []
    if max(incoming) < max(stored):
        out.append(
            LoadProblem("coverage", f"ends {max(incoming)}, but {max(stored)} is already stored")
        )
    expected = [p for p in stored if p >= since]
    gone = [p for p in expected if p not in incoming]
    if len(gone) > max(2, VANISHED_SHARE * len(expected)):
        out.append(
            LoadProblem(
                "coverage",
                f"{len(gone)} of {len(expected)} stored periods are no longer returned "
                f"(first {min(gone)})",
            )
        )
    return out


def _revisions(incoming: Mapping[date, float], stored: Mapping[date, float]) -> LoadProblem | None:
    common = sorted(p for p in stored if p in incoming)
    if len(common) < MIN_OVERLAP:
        return None
    ratios = [incoming[p] / stored[p] for p in common if stored[p]]
    if len(ratios) >= MIN_OVERLAP:
        typical = median(ratios)
        if abs(typical) > UNIT_RATIO or abs(typical) < 1 / UNIT_RATIO:
            return LoadProblem("unit", f"values are typically {typical:g} times those stored")
        spread = median(abs(r - typical) for r in ratios)
        if abs(typical - 1) > REBASE_SHIFT and spread < REBASE_SPREAD * abs(typical):
            return LoadProblem(
                "rebase",
                f"every value moved by the same factor ({typical:.4f}): a new base or unit, "
                "to be registered as a break (rule 42)",
            )
    size = pstdev(stored[p] for p in common)
    moved = sum(
        abs(incoming[p] - stored[p]) > CHANGED_SIZE * max(abs(stored[p]), size) for p in common
    )
    if moved >= CHANGED_SHARE * len(common):
        return LoadProblem("mass revision", f"{moved} of {len(common)} stored values moved a lot")
    return None


def _outliers(incoming: Mapping[date, float], stored: Mapping[date, float]) -> LoadProblem | None:
    if len(stored) < MIN_OVERLAP:
        return None
    sizes = [abs(v) for v in stored.values()]
    high, low = max(sizes), min(sizes)
    for period in sorted(p for p in incoming if p not in stored):
        size = abs(incoming[period])
        if (high and size > OUTLIER_RATIO * high) or 0 < size * OUTLIER_RATIO < low:
            return LoadProblem(
                "outlier",
                f"{period} is {incoming[period]:g}; stored values run from {low:g} to {high:g} "
                "in size",
            )
    return None


def load_problems(
    incoming: Values, stored: Values, frequency: str, today: date, since: date | None = None
) -> list[LoadProblem]:
    """Why this load must not be written yet; an empty list means it may be. `since` is the first
    period asked for: earlier stored periods are not expected back."""
    broken = [p for p, v in incoming.items() if v is not None and not math.isfinite(v)]
    if broken:
        return [LoadProblem("not a number", f"{len(broken)} values, first {min(broken)}")]
    new, old = _clean(incoming), _clean(stored)
    out = []
    future = [p for p in new if p > today]
    if future:
        out.append(LoadProblem("future period", f"{len(future)} periods, last {max(future)}"))
    spacing = _spacing(new, frequency)
    if spacing:
        out.append(spacing)
    if old:
        out += _coverage(new, old, since or REQUESTED_START.get())
        out += [p for p in (_revisions(new, old), _outliers(new, old)) if p]
    return out
