"""Before a series is retired: is the new one the same measure, fresher and more complete (rule 16)?

The numbers are compared over every shared period. They are the same when they are equal, when they
differ by one constant factor (another base year or unit), or when one is the 12-month rate of the
other. Anything else is a difference, and a person must have stated it before the swap.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date

from app.data.macro_catalog import DEFAULT_OBSERVATION_START as START

Values = Mapping[date, float]
MIN_SHARED = 12  # periods; fewer cannot show that two series are the same
RATIO_TOLERANCE = 1e-4  # relative: room for the rounding of a published index
RATE_TOLERANCE = 0.051  # percentage points: a rate published to one decimal


@dataclass(frozen=True)
class Comparison:
    shared: int
    kind: str  # "equal", "constant factor", "12-month rate", "different" or "too few"
    largest_gap: float  # in the unit compared

    @property
    def same(self) -> bool:
        return self.kind in {"equal", "constant factor", "12-month rate"}


def yearly_rate(values: Values) -> dict[date, float]:
    out = {}
    for period, value in values.items():
        if period.month == 2 and period.day == 29:
            continue
        before = values.get(period.replace(year=period.year - 1))
        if before:
            out[period] = (value / before - 1) * 100
    return out


def _gap(a: Values, b: Values) -> tuple[int, float]:
    shared = a.keys() & b.keys()
    return len(shared), max((abs(a[p] - b[p]) for p in shared), default=0.0)


def compare(old: Values, new: Values) -> Comparison:
    shared = sorted(old.keys() & new.keys())
    if len(shared) < MIN_SHARED:
        return Comparison(len(shared), "too few", 0.0)
    _, gap = _gap(old, new)
    scale = max(abs(old[p]) for p in shared) or 1.0
    if gap <= RATIO_TOLERANCE * scale:
        return Comparison(len(shared), "equal", gap)
    ratios = [old[p] / new[p] for p in shared if new[p]]
    if len(ratios) == len(shared):
        middle = sorted(ratios)[len(ratios) // 2]
        if middle and max(abs(r / middle - 1) for r in ratios) <= RATIO_TOLERANCE:
            return Comparison(len(shared), "constant factor", gap)
    for a, b in ((old, yearly_rate(new)), (yearly_rate(old), new)):
        count, rate_gap = _gap(a, b)
        if count >= MIN_SHARED and rate_gap <= RATE_TOLERANCE:
            return Comparison(count, "12-month rate", rate_gap)
    return Comparison(len(shared), "different", gap)


def replacement_problems(
    old: Values,
    new: Values,
    difference: str = "",
    *,
    adjusted: bool = False,
    starts: date | None = None,
) -> list[str]:
    """Why `new` may not replace `old`; empty when it may. `difference` is the reviewed statement
    of how the two differ, needed when the numbers do not show that they are the same."""
    if not old or not new:
        return ["one of the two series holds no values to compare"]
    problems = []
    if max(new) < max(old) or (max(new) == max(old) and not adjusted):
        problems.append(f"not fresher: it ends {max(new)}, the series it replaces {max(old)}")
    lost = [p for p in old if p >= (starts or START) and p not in new]
    if lost:
        problems.append(f"less complete: {len(lost)} periods the old series holds are missing")
    elif len(new) <= len(old) and min(new) > START and not (adjusted or starts):
        problems.append("not more complete, and its history does not reach 1990")
    found = compare(old, new)
    if not found.same and len(difference.split()) < 5:
        problems.append(
            f"not shown to be the same series ({found.kind}, {found.shared} shared periods, "
            f"largest gap {found.largest_gap:.3f}): state the difference in the decision"
        )
    return problems
