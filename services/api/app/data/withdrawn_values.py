"""Values a source has blanked after publishing them, and what QuFin does about each case.

FRED keeps every vintage, so a value it takes back stays readable in the vintage before. Taking one
back can be right (a price printed for a bank holiday) or a fault of the copy. The doctor reports
any series that loses more than a few values inside its history until a person has looked and put it
in one of the two lists below (rules 12 and 44).
"""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Withdrawal:
    on: date  # the first day FRED showed no value
    count: int  # how many values, all checked at the producer
    evidence: str


_EIA = (
    "FRED blanked these days on 16 Sep 2026. The EIA, which produces the price, still publishes "
    "every one of them with the same value: compared day by day through its API on 26 Dec 2026."
)
# A fault of FRED's copy: its own last value stands for as long as FRED shows none. Nothing is taken
# from a second source, so nothing is spliced in (rules 16 and 40).
KEPT: dict[str, Withdrawal] = {
    "DHHNGSP": Withdrawal(date(2026, 9, 16), 1768, _EIA),
    "DCOILWTICO": Withdrawal(date(2026, 9, 16), 686, _EIA),
    "DCOILBRENTEU": Withdrawal(date(2026, 9, 16), 882, _EIA),
}

# Rightly taken back: the days without a value are the publisher's own.
ACCEPTED: dict[str, str] = {
    "DEXSFUS": "337 days removed on 14 Aug 2023: all but 5 are days on which the Federal Reserve "
    "gives no pound rate either, US bank holidays",
    "DTWEXBGS": "130 days removed in 2019 and 2020: US bank holidays and days the Federal Reserve "
    "gave no rate",
}
