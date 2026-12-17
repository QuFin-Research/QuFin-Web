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
# Added 17 Dec 2026 (second batch). The retail table and building permits start only in 2017
# and 2018 (the older tables are inactive and use other definitions), so their history is short.
_INDEX_NOTE = "Index, 2002=100"
STATCAN_SERIES += (
    StatcanSeries(
        "STATCAN_CORE_CPI",
        41690924,
        "18-10-0006-01",
        "Consumer price index, all-items excluding food and energy, seasonally adjusted",
        _INDEX_NOTE,
        0,
        "core_consumer_prices",
        "inflation",
        "index",
        None,
        "lagging",
        "Prices follow activity with a lag.",
        "pct",
        "Statistics Canada Consumer Price Index",
        (1, 25),
        "Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_SERVICES_CPI",
        41691230,
        "18-10-0004-01",
        "Consumer price index, services, not seasonally adjusted",
        _INDEX_NOTE,
        0,
        "services_prices",
        "inflation",
        "index",
        None,
        "lagging",
        "Services prices follow wages and demand with a lag.",
        "pct",
        "Statistics Canada Consumer Price Index",
        (1, 25),
        "Not Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_HOUSEHOLD_SPENDING",
        61989012,
        "36-10-0107-01",
        "Household final consumption expenditure, chained (2017) dollars, seasonally adjusted "
        "at annual rates",
        _CHAINED,
        6,
        "real_consumer_spending",
        "growth",
        "amount_currency",
        "CAD",
        "coincident",
        "Households spend as the cycle runs.",
        "pct",
        "Statistics Canada national accounts",
        (5, 1),
        "Seasonally Adjusted",
        "Quarterly",
    ),
    StatcanSeries(
        "STATCAN_GOVERNMENT_DEBT",
        111463452,
        "36-10-0467-01",
        "General government gross debt, all levels, quarterly",
        "Millions of Canadian dollars",
        6,
        "government_debt_outstanding",
        "fiscal",
        "amount_currency",
        "CAD",
        "lagging",
        "Debt builds through downturns and stays.",
        "pct",
        "Statistics Canada general government debt",
        (5, 15),
        "Not Seasonally Adjusted",
        "Quarterly",
    ),
    StatcanSeries(
        "STATCAN_RETAIL_SALES",
        1446870151,
        "20-10-0067-01",
        "Retail sales in current prices, retail trade, seasonally adjusted",
        "Millions of Canadian dollars",
        6,
        "retail_food_services_sales",
        "growth",
        "amount_currency",
        "CAD",
        "coincident",
        "Households spend as the cycle runs.",
        "pct",
        "Statistics Canada retail trade",
        (2, 22),
        "Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_RETAIL_VOLUME",
        1446870181,
        "20-10-0067-01",
        "Retail sales, chained Fisher volume, retail trade, seasonally adjusted",
        "Millions of Canadian dollars, chained (2017) dollars",
        6,
        "retail_trade_volume",
        "growth",
        "amount_currency",
        "CAD",
        "coincident",
        "Households spend as the cycle runs, so retail volumes move with it.",
        "pct",
        "Statistics Canada retail trade",
        (2, 22),
        "Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_CONSUMER_CREDIT",
        1231415611,
        "36-10-0639-01",
        "Credit liabilities of households, non-mortgage loans, seasonally adjusted",
        "Millions of Canadian dollars",
        6,
        "consumer_credit",
        "policy",
        "amount_currency",
        "CAD",
        "lagging",
        "Household borrowing follows income and confidence.",
        "pct",
        "Statistics Canada credit liabilities",
        (2, 28),
        "Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_BUSINESS_LOANS",
        1231415689,
        "36-10-0640-01",
        "Credit liabilities of private non-financial corporations, non-mortgage loans from "
        "chartered banks, seasonally adjusted",
        "Millions of Canadian dollars",
        6,
        "business_loans",
        "policy",
        "amount_currency",
        "CAD",
        "lagging",
        "Bank loans to companies keep growing late into an upturn.",
        "pct",
        "Statistics Canada credit liabilities",
        (2, 28),
        "Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_BUILDING_PERMITS",
        1675119645,
        "34-10-0292-01",
        "Building permits, total residential and non-residential, value, seasonally adjusted",
        "Thousands of Canadian dollars",
        3,
        "building_permits",
        "growth",
        "amount_currency",
        "CAD",
        "leading",
        "Permits come before construction and the jobs it brings.",
        "pct",
        "Statistics Canada building permits",
        (2, 20),
        "Seasonally Adjusted",
    ),
)
STATCAN_BY_ID = {s.id: s for s in STATCAN_SERIES}
