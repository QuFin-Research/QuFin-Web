"""Canada yields from the Bank of Canada Valet API (original producer; terms read 17 Dec 2026)."""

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
)  # fmt: skip
BOC_BY_ID = {s.id: s for s in BOC_SERIES}
