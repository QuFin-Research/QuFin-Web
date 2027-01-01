"""A new figure that moves far beyond anything its series has done before (rule 40.4).

It is a reason to look at the figure, never to change it. The change is the percent change, or the
difference where a value is zero or negative. A change is a jump when it is more than `SPREADS`
robust standard deviations (the median absolute deviation) from the usual change AND larger than
every earlier one but the largest. One earlier outlier so does not hide a later break of its size;
a move the series has made twice or more before is not raised, which is accepted. A large change
taken straight back (one wrong figure, or a one-off) is one event, not two, so it hides nothing.
"""

from datetime import date
from itertools import pairwise
from statistics import median

MIN_CHANGES = 36  # with less history than this, what is unusual cannot be told
SPREADS = 8.0
NEWEST = 3  # the figures judged: older ones have been seen by earlier runs
RETURNED = 0.1  # taken back: what is left is at most this share of the move
_MAD = 1.4826  # scales the median absolute deviation to a standard deviation


def _once(figures: list[float], changes: list[float], usual: float, limit: float) -> list[float]:
    """The size of each earlier move. A large change that was taken back, the figure after it
    (nearly) where the one before it was, counts once. `changes[k]` leads to `figures[k + 1]`."""
    sizes: list[float] = []
    open_move = False  # the change before was large and has not been matched
    for k, change in enumerate(changes):
        size = abs(change - usual)
        if size > limit and open_move:
            before, after = figures[k - 1], figures[k + 1]
            net = after / before - 1 if min(figures) > 0 else after - before
            if (change - usual) * (changes[k - 1] - usual) < 0 and abs(net - usual) <= max(
                limit, RETURNED * min(size, abs(changes[k - 1] - usual))
            ):
                sizes[-1], open_move = max(sizes[-1], size), False
                continue
        open_move = size > limit
        sizes.append(size)
    return sizes


def jumps(values: list[tuple[date, float]]) -> list[date]:
    """The periods among the newest that jumped. `values` are in period order."""
    figures = [v for _, v in values]
    relative = bool(figures) and min(figures) > 0
    changes = [b / a - 1 if relative else b - a for a, b in pairwise(figures)]
    found = []
    for i in range(max(MIN_CHANGES, len(changes) - NEWEST), len(changes)):
        past = changes[:i]
        usual = median(past)
        distances = [abs(c - usual) for c in past]
        spread, distance = _MAD * median(distances), abs(changes[i] - usual)
        limit = SPREADS * spread
        if (
            spread
            and distance > limit
            and distance > sorted(_once(figures[: i + 1], past, usual, limit))[-2]
        ):
            found.append(values[i + 1][0])
    return found
