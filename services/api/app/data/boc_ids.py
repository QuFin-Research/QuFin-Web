"""Canada yields and financial stress from the Bank of Canada Valet API (original producer; terms
read 17 Dec 2026).

The stress index (`FVI_FSI_CAN`, seven markets, higher is more stress) is monthly from January 1981,
to two decimals. The Bank states no publication day: November 2026 was there on 26 December, so it
is dated the 10th of the second month after (rule 9: late is safe).
"""

from dataclasses import dataclass
from typing import Literal

BOC_COUNTRY = "CA"
BOC_RELEASE = "Bank of Canada yields"


@dataclass(frozen=True)
class BocSeries:
    id: str
    code: str  # Valet series name
    title: str
    concept: str
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    dimension: Literal["markets", "sentiment"] = "markets"
    units: str = "Percent per annum"
    unit_kind: str = "rate_percent"
    frequency: Literal["Daily", "Monthly"] = "Daily"
    release_name: str = BOC_RELEASE


_REASON = "Bond yields price expected growth and policy before they show in the data."
BOC_SERIES: tuple[BocSeries, ...] = (
    BocSeries(
        "BOC_YIELD_2Y", "BD.CDN.2YR.DQ.YLD",
        "Government of Canada benchmark bond yield, 2-year, daily", "yield_2y", "leading", _REASON,
    ),
    BocSeries(
        "BOC_YIELD_10Y", "BD.CDN.10YR.DQ.YLD",
        "Government of Canada benchmark bond yield, 10-year, daily", "yield_10y", "leading",
        _REASON,
    ),
    BocSeries(
        "BOC_TBILL_3M", "TB.CDN.90D.MID",
        "Government of Canada treasury bills, 3-month, mid-market yield, daily", "yield_3m",
        "leading", "Short rates follow the policy rate closely, which leads the cycle.",
    ),
    BocSeries(
        "BOC_FINANCIAL_STRESS", "FVI_FSI_CAN", "Canadian financial stress index",
        "financial_stress", "leading", "Credit gets tight before firms and households cut back.",
        "sentiment",
        "Index, higher is more stress", "index", "Monthly", "Bank of Canada financial stress index",
    ),
)  # fmt: skip
BOC_BY_ID = {s.id: s for s in BOC_SERIES}
