"""How each supplier is asked: one table that every program goes by (rules 27, 28 and 35).

The gap between two requests comes from the connector (`HttpSource.min_interval`); the windows,
the share kept for releases, the pace at a release and the daily probe's share are here. A window
is set below what the supplier publishes; where it publishes nothing the figure is QuFin's own.
"""

from dataclasses import dataclass
from datetime import timedelta

MINUTE, HOUR, DAY = 60.0, 3600.0, 86400.0


@dataclass(frozen=True)
class Policy:
    # (requests, seconds): the most in any window, counted across every program.
    windows: tuple[tuple[int, float], ...] = ((1800, HOUR), (5000, DAY))
    reserve: float = 0.2  # the share of each window only release work may use
    release_every: timedelta = timedelta(minutes=2)  # between asks in a release window
    probe_per_run: int = 200  # series the daily probe reads in one run
    basis: str = "none stated: QuFin's own ceiling"


POLICIES: dict[str, Policy] = {
    "fred": Policy(((100, MINUTE), (20000, DAY)), probe_per_run=400),
    "bls": Policy(((40, 10.0), (400, DAY)), 0.5, probe_per_run=50, basis="50 in 10 s, 500 a day"),
    "eia": Policy(((4, 1.0), (4000, HOUR)), basis="informal: under 5 a second, 9,000 an hour"),
    "eurostat": Policy(((1500, HOUR), (8000, DAY)), probe_per_run=600),
    "ons": Policy(((60, 10.0), (3000, DAY)), basis="120 in 10 s"),
    "scb": Policy(((15, 10.0), (3000, DAY)), basis="30 in 10 s"),
    "datagovmy": Policy(
        ((3, MINUTE), (1000, DAY)),
        release_every=timedelta(minutes=10),
        probe_per_run=40,
        basis="4 a minute",
    ),
    "statsnz": Policy(
        ((5, MINUTE), (500, DAY)),
        release_every=timedelta(minutes=10),
        probe_per_run=40,
        basis="robots.txt: 10 s apart",
    ),
    "oecd": Policy(
        ((40, HOUR), (600, DAY)),
        0.375,
        release_every=timedelta(minutes=5),
        probe_per_run=20,
        basis="refused after about 70 an hour",
    ),
    **{
        source: Policy(
            ((600, HOUR), (3000, DAY)), release_every=timedelta(minutes=15), probe_per_run=100
        )
        for source in ("bis", "imf", "worldbank", "wto")
    },
}
DEFAULT = Policy()
# Connectors that reach the same supplier share its limit.
SAME_SUPPLIER = {"abs-gfs": "abs", "boj_trade": "boj", "census_trade": "census"}
_PER = {1.0: "second", 10.0: "10 seconds", MINUTE: "minute", HOUR: "hour", DAY: "day"}


def supplier(source: str) -> str:
    return SAME_SUPPLIER.get(source, source)


def policy(source: str) -> Policy:
    return POLICIES.get(supplier(source), DEFAULT)


def allowed(source: str) -> str:
    """The supplier's ceilings in words, such as "100 a minute, 20,000 a day"."""
    return ", ".join(f"{n:,} a {_PER[window]}" for n, window in policy(source).windows)
