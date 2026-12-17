"""Canada series from Statistics Canada's Web Data Service (original producer for all but the
housing starts, which CMHC compiles and Statistics Canada republishes, and the money supply and
central government balance, which are the Bank of Canada's and the Department of Finance's tables
carried by Statistics Canada). Licence: Statistics Canada Open Licence, read 17 Dec 2026.

Each series is one vector. `scalar` is the table's own scale (3 thousands, 6 millions), checked on
every load. `release` is (months after the period's first month, day of that month): dated late
(rule 9) from the releases seen on 17 Dec 2026 (each point's `releaseTime`), rolled forward
off weekends.
"""

from dataclasses import dataclass
from typing import Literal

STATCAN_COUNTRY = "CA"


@dataclass(frozen=True)
class StatcanSeries:
    id: str
    vector: int
    table: str
    title: str
    units: str
    scalar: int
    concept: str
    dimension: Literal["growth", "inflation", "labour", "policy", "external", "fiscal", "housing"]
    unit_kind: str
    currency: str | None
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]
    release_name: str
    release: tuple[int, int]
    adjustment: str
    frequency: Literal["Monthly", "Quarterly"] = "Monthly"


_CHAINED = "Millions of Canadian dollars, chained (2017) dollars"
STATCAN_SERIES: tuple[StatcanSeries, ...] = (
    StatcanSeries(
        "STATCAN_HOUSING_STARTS", 52300157, "34-10-0158-01",
        "Housing starts, all areas, Canada, seasonally adjusted at annual rates",
        "Thousands of units", 3, "housing_starts", "housing", "count", None,
        "leading", "Builders start homes ahead of the spending and jobs they bring.", "pct",
        "Statistics Canada housing starts", (1, 20), "Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_IP", 65201219, "36-10-0434-01",
        "GDP at basic prices, industrial production, monthly, seasonally adjusted at annual rates",
        _CHAINED, 6, "industrial_production", "growth", "amount_currency", "CAD",
        "coincident", "Output is the cycle itself: production moves with it.", "pct",
        "Statistics Canada GDP by industry", (2, 30), "Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_UNEMP_DURATION", 1078668390, "14-10-0342-01",
        "Average weeks unemployed, 15 years and over, seasonally adjusted",
        "Weeks", 0, "unemployment_duration", "labour", "other", None,
        "lagging", "Searches lengthen after a downturn has begun and shorten late.", "pct",
        "Statistics Canada Labour Force Survey", (1, 14), "Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_EMPLOYMENT", 2062811, "14-10-0287-01",
        "Employment, 15 years and over, seasonally adjusted",
        "Thousands of persons", 3, "employment", "labour", "count", None,
        "coincident", "Employment moves with output as firms hire and shed workers.", "pct",
        "Statistics Canada Labour Force Survey", (1, 14), "Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_ULC", 1409159, "36-10-0206-01",
        "Unit labour cost, business sector, seasonally adjusted",
        "Index, 2017=100", 0, "unit_labour_costs", "inflation", "index", None,
        "lagging", "Labour costs per unit of output follow the cycle with a lag.", "pct",
        "Statistics Canada productivity and unit labour cost", (5, 5), "Seasonally Adjusted",
        "Quarterly",
    ),
    StatcanSeries(
        "STATCAN_M2", 41552796, "10-10-0116-01",
        "M2 (gross), month-end, seasonally adjusted",
        "Millions of Canadian dollars", 6, "money_supply", "policy", "amount_currency", "CAD",
        "leading", "Money growth feeds spending and prices with a lag.", "pct",
        "Bank of Canada monetary aggregates (Statistics Canada)", (2, 22), "Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_TRADE_BALANCE", 87008984, "12-10-0011-01",
        "Merchandise trade balance, all countries, balance of payments basis, seasonally adjusted",
        "Millions of Canadian dollars", 6, "trade_balance", "external", "amount_currency", "CAD",
        "coincident", "Exports and imports move with demand at home and abroad.", "diff",
        "Statistics Canada international merchandise trade", (2, 10), "Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_CURRENT_ACCOUNT", 61915304, "36-10-0018-01",
        "Current account balance, seasonally adjusted, quarterly",
        "Millions of Canadian dollars", 6, "current_account", "external", "amount_currency",
        "CAD", "coincident", "Trade and income flows follow the cycle at home and abroad.",
        "diff", "Statistics Canada balance of international payments", (5, 5),
        "Seasonally Adjusted", "Quarterly",
    ),
    StatcanSeries(
        "STATCAN_CORPORATE_PROFITS", 66462652, "36-10-0125-01",
        "Corporation profits before taxes, total corporations, seasonally adjusted at annual rates",
        "Millions of Canadian dollars", 6, "corporate_profits", "growth", "amount_currency",
        "CAD", "coincident", "Profits rise and fall with sales as the cycle runs.", "pct",
        "Statistics Canada national accounts", (5, 1), "Seasonally Adjusted", "Quarterly",
    ),
    StatcanSeries(
        "STATCAN_BUDGET_BALANCE", 86822775, "10-10-0133-01",
        "Central government budgetary balance, deficit (-) or surplus (+), monthly",
        "Millions of Canadian dollars", 6, "budget_balance", "fiscal", "amount_currency", "CAD",
        "coincident", "Tax revenue and spending follow the cycle.", "diff",
        "Statistics Canada central government operations", (3, 1), "Not Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_IPPI", 1230995983, "18-10-0265-01",
        "Industrial product price index, total, monthly",
        "Index, 2020=100", 0, "industrial_producer_prices", "inflation", "index", None,
        "coincident", "Factory prices follow input costs and demand as the cycle runs.", "pct",
        "Statistics Canada industrial product price index", (1, 25), "Not Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_WHOLESALE_SALES", 52367637, "20-10-0074-01",
        "Wholesale trade sales, total, seasonally adjusted",
        "Thousands of Canadian dollars", 3, "wholesale_sales", "growth", "amount_currency", "CAD",
        "coincident", "Distributors sell as retailers and factories order: sales follow the cycle.",
        "pct", "Statistics Canada wholesale trade", (2, 20), "Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_JOB_VACANCIES", 1481212145, "14-10-0432-01",
        "Job vacancies, Canada, seasonally adjusted",
        "Number", 0, "job_openings", "labour", "count", None,
        "leading", "Firms post vacancies before they hire.", "pct",
        "Statistics Canada job vacancies", (2, 28), "Seasonally Adjusted",
    ),
)  # fmt: skip
STATCAN_BY_ID = {s.id: s for s in STATCAN_SERIES}
