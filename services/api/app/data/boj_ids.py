"""Japanese series the Bank of Japan produces itself, from its Time-Series Data Search.

The older periods of Ministry of Finance series, which the Bank also carries, are in `mof_ids.py`.
Commercial copying needs the Bank's permission, so every series is tagged License (rule 7).
"""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

BOJ_COUNTRY = "JP"
BOJ_PUBLISHER = "Bank of Japan"


@dataclass(frozen=True)
class BojSeries:
    id: str
    db: str
    code: str
    title: str
    units: str
    concept: str
    dimension: Literal["inflation", "policy"]
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    unit_kind: str
    release_name: str
    frequency: Literal["Monthly", "Quarterly"] = "Monthly"
    adjustment: str = "Not Seasonally Adjusted"
    currency: str | None = None
    months_later: int = 1  # the release month, counted from the period


BOJ_SERIES: tuple[BojSeries, ...] = (
    # Read 29 Dec 2026: January 1985 to November 2026, no month missing. The Bank links the older
    # bases to 2020 itself, so no join is made here. The headline index (PRCG20_2200000000) holds
    # the consumption tax and steps up when it rises: 1.93% in April 1997 against 0.00% here, 2.91%
    # in April 2014 against 0.19%. The US and European indexes leave such taxes out. Factory
    # goods are 892.3 of the 1,000 weights; farm goods, minerals, power and scrap are the rest.
    BojSeries(
        "BOJ_PPI",
        "PR01",
        "PRCG20_1200000000",
        "Corporate goods price index of Japan: producer prices excluding consumption tax, "
        "all commodities",
        "Index, 2020=100",
        "industrial_producer_prices",
        "inflation",
        "leading",
        "Factory prices feed through to consumer prices.",
        "index",
        "BoJ Corporate Goods Price Index",
    ),
    # Read 30 Dec 2026: April 2003 to October 2026, when the monthly averages already held
    # November. Month-end amounts, as the OECD has them.
    BojSeries(
        "BOJ_M3_SA",
        "MD02",
        "MAM1XEM3M3MO",
        "M3, amounts outstanding at the end of the month",
        "100 Millions of Yen",
        "money_supply",
        "policy",
        "leading",
        "Money growth feeds spending and prices with a lag.",
        "amount_currency",
        "BoJ Money Stock",
        adjustment="Seasonally Adjusted",
        currency="JPY",
        months_later=2,
    ),
)
BOJ_BY_ID = {s.id: s for s in BOJ_SERIES}


def boj_release(period: date, months_later: int = 1) -> date:
    """Prices come in the second week of the next month (November on 10 December 2026, December due
    on 14 January 2027), month-end money a month later: dated the 16th, or the next weekday, erring
    late (rule 9). Japanese holidays are not tracked."""
    month = period.month - 1 + months_later
    day = date(period.year + month // 12, month % 12 + 1, 16)
    while day.weekday() > 4:
        day += timedelta(days=1)
    return day
