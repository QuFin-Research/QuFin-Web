"""Euro area official reserves excluding gold, in US dollars, from the Eurosystem (RAS).

The concept (`fx_reserves`) is "official reserves except gold, in US dollars", as the IMF's
"total reserves excluding gold" for other economies. The ECB's reserve dataset (RAS, "International
Reserves of the Eurosystem", monthly) publishes total reserve assets and gold separately, not their
difference, so this one stored series is derived: total reserve assets less gold, both in millions
of US dollars from the same dataset and month (Nov 2026: 1,858,526 - 1,267,021 = 591,505; the
parts check: foreign currency reserves 349,417 + SDR holdings 205,337 + IMF reserve position
36,751 = 591,505). Keys read 16 Dec 2026.
"""

from dataclasses import dataclass

FLOW = "RAS"


@dataclass(frozen=True)
class EcbDerived:
    id: str
    concept: str
    title: str
    total_key: str
    minus_key: str


ECB_RESERVES_XGOLD = EcbDerived(
    "RAS.XGOLD.USD",
    "fx_reserves",
    "Eurosystem official reserve assets excluding gold, millions of US dollars "
    "(total reserve assets less gold)",
    "M.N.U2.W1.S121.S1.LE.A.FA.R.F._Z.USD.X1._X.N.ALL",
    "M.N.U2.W1.S121.S1.LE.A.FA.R.F11._Z.USD.XAU.M.N.ALL",
)
ECB_DERIVED: dict[str, EcbDerived] = {ECB_RESERVES_XGOLD.id: ECB_RESERVES_XGOLD}
