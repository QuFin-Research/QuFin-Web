"""Whether an older table, put on the present series' level by a fixed factor, still fits it.

The factor of a join is taken from the first year both tables hold (rule 40, point 6). When the
present table moves to a new base year, the factor is out of date and the older periods would stand
at a false level; the load must stop then.
"""

from collections.abc import Iterable
from datetime import date

REBASED = 0.02  # more than revisions move the first shared year

Points = Iterable[tuple[date, float]]


def still_fits(older: Points, present: Points) -> bool:
    """`older` already carries its factor. False when the two share no period to compare."""
    held = dict(present)
    shared = [(p, v, held[p]) for p, v in older if held.get(p)]
    year = min((p.year for p, _, _ in shared), default=0)
    first = [(v, now) for p, v, now in shared if p.year == year]
    return bool(first) and abs(sum(v for v, _ in first) / sum(n for _, n in first) - 1) <= REBASED
