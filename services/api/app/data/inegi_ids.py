"""Mexican series from INEGI, the statistics office (read 29 Dec 2026).

INEGI gives most trade series the same name ("46 Comercio al por menor") whatever they measure, so
each number below was placed in INEGI's own topic tree first: sales, staff, pay and purchases are
separate branches. The trade survey (EMEC) reports revenue with inflation taken out ("ingresos
reales" in its releases), so it does not fill the gaps of sales in current money: the two series
from it are stand-ins (`stand_ins.py`). Its retail index is not loaded, because Mexico already
holds the same measure from the OECD (`OECD_RETAIL_MEX`).
"""

from dataclasses import dataclass
from datetime import date
from typing import Literal

from app.data.banxico_ids import _later

INEGI_COUNTRY = "MX"
INEGI = "INEGI"


@dataclass(frozen=True)
class InegiSeries:
    id: str
    code: str  # the indicator number in the Economic Information Bank (BIE)
    title: str
    units: str
    concept: str
    dimension: Literal["inflation", "growth"]
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    release_name: str
    release_lag: tuple[int, int]  # months after the period, day: after the usual day (rule 9)
    adjustment: str = "Not Seasonally Adjusted"

    def release(self, period: date) -> date:
        return _later(period, *self.release_lag)


# November came out on 9 December 2026 and October's trade survey on 17 December 2026.
_PPI, _TRADE = (1, 12), (2, 24)
_PPI_UNITS, _TRADE_UNITS = "Index, July 2019=100", "Index, 2018=100"

INEGI_SERIES: tuple[InegiSeries, ...] = (
    InegiSeries(
        "INEGI_PPI",
        "910492",
        "Producer price index of Mexico: total production, oil and services included",
        _PPI_UNITS,
        "producer_prices",
        "inflation",
        "coincident",
        "Producer prices move with industrial activity and input costs.",
        "INEGI Producer Price Index",
        _PPI,
    ),
    InegiSeries(
        "INEGI_PPI_MANUFACTURING",
        "910503",
        "Producer price index of Mexico: total production, manufacturing (31-33)",
        _PPI_UNITS,
        "industrial_producer_prices",
        "inflation",
        "coincident",
        "Factory prices follow input costs and demand as the cycle runs.",
        "INEGI Producer Price Index",
        _PPI,
    ),
    InegiSeries(
        "INEGI_WHOLESALE_REVENUE",
        "718536",
        "Wholesale trade of Mexico: real revenue from goods and services supplied",
        _TRADE_UNITS,
        "mx_wholesale_revenue_real",
        "growth",
        "coincident",
        "Wholesalers sell more as production and shops do.",
        "INEGI Monthly Survey of Trade Companies",
        _TRADE,
        "Seasonally Adjusted",
    ),
    InegiSeries(
        "INEGI_CAR_DEALER_REVENUE",
        "720090",
        "Retail of cars and light trucks, Mexico (4681): real revenue from goods and services "
        "supplied",
        _TRADE_UNITS,
        "mx_car_dealer_revenue_real",
        "growth",
        "coincident",
        "Households buy cars when income and credit allow.",
        "INEGI Monthly Survey of Trade Companies",
        _TRADE,
    ),
)
INEGI_BY_ID = {s.id: s for s in INEGI_SERIES}
