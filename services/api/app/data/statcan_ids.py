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


@dataclass(frozen=True)
class EarlierTable:
    """An archived or replaced table of the same measure, read for the periods before the newer
    table starts (rule 40). Values are as published, not rescaled beyond the unit; where the two
    tables differ in level at the join, HISTORY_NOTES says so."""

    vector: int
    table: str
    scalar: int
    # One fixed factor onto the present series, from the first year both hold (rule 40, point 6):
    # the older table is in the dollars of another year. The load stops if they no longer agree.
    factor: float = 1.0
    minus: int | None = None  # a second vector of the table, taken away from the first


# Newest table first. Checked at Statistics Canada on 19 Dec 2026 (docs/assumptions-register.md).
EARLIER: dict[str, tuple[EarlierTable, ...]] = {
    "STATCAN_RETAIL_SALES": (EarlierTable(52367097, "20-10-0008-01", 3),),
    "STATCAN_BUILDING_PERMITS": (
        EarlierTable(1578843489, "34-10-0285-01", 3),
        EarlierTable(4667, "34-10-0008-01", 3),
    ),
    "STATCAN_FACTORY_ORDERS": (EarlierTable(723019, "16-10-0077-01", 3),),
    # Exports less imports, balance of payments basis, 1988 to 2014-09; read on 30 Dec 2026.
    "STATCAN_TRADE_BALANCE": (
        EarlierTable(54056221, "12-10-0070-01", 6, 1.004682, minus=54056193),
    ),
    "STATCAN_WHOLESALE_SALES": (EarlierTable(25411, "20-10-0044-01", 3),),
    # Basic prices, 1997 dollars, NAICS, 1981 to 2007-07; read on 29 Dec 2026.
    "STATCAN_IP": (EarlierTable(2044343, "36-10-0393-01", 6, 1.388460),),
    "STATCAN_GDP_MONTHLY": (EarlierTable(2036138, "36-10-0390-01", 6, 1.503303),),
    # The 1992 basket on its own base, September 1978 to 1997; read on 29 Dec 2026.
    "STATCAN_CORE_CPI": (EarlierTable(533104, "18-10-0014-01", 0, 0.652507),),
    # Chained volume, 2004 to 2022, then 1997 dollars on the older industry grouping, 1992 to
    # March 2004. The second factor is onto the present series, through the first table.
    "STATCAN_RETAIL_VOLUME": (
        EarlierTable(115117063, "20-10-0078-01", 6, 1.083388),
        EarlierTable(3821565, "20-10-0028-01", 6, 1.335586),
    ),
}
# Bank of Canada yields: Statistics Canada table 10-10-0139-01 carries the Bank's own daily
# series from 1960 (vectors checked equal to the Valet values over 2001-2012, no mismatch).
BOC_EARLIER: dict[str, int] = {
    "BOC_YIELD_10Y": 39055,
    "BOC_YIELD_2Y": 39051,
    "BOC_TBILL_3M": 39065,
}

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
        "STATCAN_NEW_HOME_SALES", 1930469, "34-10-0149-01",
        "New homes sold and finished (absorptions), detached and semi-detached, metropolitan areas",
        "Units", 0, "new_home_sales", "housing", "count", None,
        "coincident", "Homes are counted once sold and built, so later than the contract.", "pct",
        "Statistics Canada new home absorptions", (1, 20), "Not Seasonally Adjusted",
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
# Third batch, 17 Dec 2026: the series the second opinion marked "include", each found in the
# catalogue and its vector read first. The monthly or quarterly table is taken where a measure is
# published at more than one frequency (rule 38b).
_CAD_M = "Millions of Canadian dollars"
STATCAN_SERIES += (
    StatcanSeries(
        "STATCAN_AUTO_SALES",
        1617802379,
        "20-10-0085-01",
        "New motor vehicle sales, total, dollars, not seasonally adjusted",
        "Thousands of Canadian dollars",
        3,
        "auto_dealer_sales",
        "growth",
        "amount_currency",
        "CAD",
        "coincident",
        "Households buy cars as income and credit allow.",
        "pct",
        "Statistics Canada new motor vehicle sales",
        (2, 20),
        "Not Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_FACTORY_ORDERS",
        800913,
        "16-10-0047-01",
        "Manufacturing new orders, seasonally adjusted",
        "Thousands of Canadian dollars",
        3,
        "factory_orders",
        "growth",
        "amount_currency",
        "CAD",
        "leading",
        "Orders come before the output and jobs they bring.",
        "pct",
        "Statistics Canada manufacturing",
        (2, 20),
        "Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_IIP_ASSETS",
        61916452,
        "36-10-0485-01",
        "International investment position, total assets, all countries, market value",
        _CAD_M,
        6,
        "external_assets",
        "external",
        "amount_currency",
        "CAD",
        "lagging",
        "Foreign holdings build up over years, with the cycle and the exchange rate.",
        "pct",
        "Statistics Canada international investment position",
        (5, 15),
        "Not Seasonally Adjusted",
        "Quarterly",
    ),
    StatcanSeries(
        "STATCAN_IIP_LIABILITIES",
        61916524,
        "36-10-0485-01",
        "International investment position, total liabilities, all countries, market value",
        _CAD_M,
        6,
        "external_liabilities",
        "external",
        "amount_currency",
        "CAD",
        "lagging",
        "Foreign claims build up over years, with the cycle and the exchange rate.",
        "pct",
        "Statistics Canada international investment position",
        (5, 15),
        "Not Seasonally Adjusted",
        "Quarterly",
    ),
    StatcanSeries(
        "STATCAN_NET_IIP",
        61916596,
        "36-10-0485-01",
        "Canada's net international investment position, all countries, market value",
        _CAD_M,
        6,
        "net_international_investment_position",
        "external",
        "amount_currency",
        "CAD",
        "lagging",
        "The net position moves slowly with the current account.",
        "diff",
        "Statistics Canada international investment position",
        (5, 15),
        "Not Seasonally Adjusted",
        "Quarterly",
    ),
    StatcanSeries(
        "STATCAN_HOUSEHOLD_INCOME",
        62305981,
        "36-10-0112-01",
        "Household disposable income, current and capital accounts, seasonally adjusted at "
        "annual rates",
        _CAD_M,
        6,
        "personal_income",
        "growth",
        "amount_currency",
        "CAD",
        "coincident",
        "Incomes rise and fall with jobs and pay as the cycle runs.",
        "pct",
        "Statistics Canada national accounts",
        (5, 5),
        "Seasonally Adjusted",
        "Quarterly",
    ),
    StatcanSeries(
        "STATCAN_COMPENSATION_PER_HOUR",
        1409158,
        "36-10-0206-01",
        "Total compensation per hour worked, business sector, seasonally adjusted",
        "Index, 2017=100",
        0,
        "employment_cost_index",
        "inflation",
        "index",
        None,
        "lagging",
        "Pay follows the labour market with a lag.",
        "pct",
        "Statistics Canada productivity and unit labour cost",
        (5, 10),
        "Seasonally Adjusted",
        "Quarterly",
    ),
    StatcanSeries(
        "STATCAN_PUBLIC_DEBT_CHARGES",
        86822779,
        "10-10-0133-01",
        "Central government public debt charges (interest on the federal debt), monthly",
        _CAD_M,
        6,
        "government_interest_expense",
        "fiscal",
        "amount_currency",
        "CAD",
        "lagging",
        "Interest costs follow past borrowing and rates.",
        "pct",
        "Statistics Canada central government operations",
        (3, 1),
        "Not Seasonally Adjusted",
    ),
)

# Weak proxies, 18 Dec 2026 (rule 39): a different measure standing in for an indicator Canada
# has no series for. Each sits under its own Canadian concept, never the shared one, so no
# cross-country chart can draw it against the real indicator.
STATCAN_SERIES += (
    StatcanSeries(
        "STATCAN_NEW_HOUSING_PRICES",
        111955442,
        "18-10-0205-01",
        "New housing price index, total (house and land), Canada, monthly",
        "Index, December 2016=100",
        0,
        "ca_new_housing_prices",
        "growth",
        "index",
        None,
        "coincident",
        "Builders' prices follow demand for new homes and the cost of building.",
        "pct",
        "Statistics Canada new housing price index",
        (1, 22),
        "Not Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_COMMERCIAL_CONSTRUCTION_PRICES",
        1617908172,
        "18-10-0289-01",
        "Building construction price index, commercial buildings, 15 metropolitan areas, quarterly",
        "Index, 2023=100",
        0,
        "ca_commercial_construction_prices",
        "growth",
        "index",
        None,
        "lagging",
        "Contractors' prices follow demand for new buildings and the cost of inputs.",
        "pct",
        "Statistics Canada building construction price indexes",
        (3, 30),
        "Not Seasonally Adjusted",
        "Quarterly",
    ),
    StatcanSeries(
        "STATCAN_RAW_MATERIALS_PRICES",
        1230998135,
        "18-10-0268-01",
        "Raw materials price index, total, monthly",
        "Index",
        0,
        "ca_raw_materials_prices",
        "inflation",
        "index",
        None,
        "leading",
        "The price of inputs reaches factory prices a few months later.",
        "pct",
        "Statistics Canada raw materials price index",
        (1, 25),
        "Not Seasonally Adjusted",
    ),
)
# Canada's own measures, 28 Dec 2026 (owner's decision; docs/proposal-country-own-indicators.md):
# what tells how Canada is doing, whether or not another country has it. Judged on Canada's own
# history only. Employment insurance claims are the owner's exception to the load procedure: their
# fall of 23% in December 2006 and rise of 38% in January 2007 are not explained at the source.
STATCAN_SERIES += (
    StatcanSeries(
        "STATCAN_GDP_MONTHLY",
        65201210,
        "36-10-0434-01",
        "GDP at basic prices, all industries, monthly, seasonally adjusted at annual rates",
        _CHAINED,
        6,
        "ca_monthly_gdp",
        "growth",
        "amount_currency",
        "CAD",
        "coincident",
        "Output is the cycle itself; a monthly figure dates a turn inside the quarter.",
        "pct",
        "Statistics Canada GDP by industry",
        (2, 30),
        "Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_POPULATION_15",
        2062809,
        "14-10-0287-01",
        "Population, 15 years and over, Labour Force Survey",
        "Thousands of persons",
        3,
        "ca_population_15_and_over",
        "labour",
        "count",
        None,
        "leading",
        "More people of working age add to housing demand and labour supply before output.",
        "pct",
        "Statistics Canada Labour Force Survey",
        (1, 14),
        "Not Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_PARTICIPATION_RATE",
        2062816,
        "14-10-0287-01",
        "Participation rate, 15 years and over, seasonally adjusted",
        "Percent",
        0,
        "ca_participation_rate",
        "labour",
        "rate_percent",
        None,
        "coincident",
        "People enter the labour force when jobs are easy to find and leave when they are not.",
        "diff",
        "Statistics Canada Labour Force Survey",
        (1, 14),
        "Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_HOURS_WORKED",
        4391505,
        "14-10-0289-01",
        "Total actual hours worked at main job, all industries, seasonally adjusted",
        "Thousands of hours",
        3,
        "ca_hours_worked",
        "labour",
        "other",
        None,
        "coincident",
        "Firms change hours along with output, often before they change staff.",
        "pct",
        "Statistics Canada Labour Force Survey",
        (1, 14),
        "Seasonally Adjusted",
    ),
    StatcanSeries(
        "STATCAN_PRIMARY_INCOME",
        62305963,
        "36-10-0112-01",
        "Primary household income, before government transfers and tax, seasonally adjusted at "
        "annual rates",
        _CAD_M,
        6,
        "ca_primary_household_income",
        "growth",
        "amount_currency",
        "CAD",
        "coincident",
        "Pay, self-employment and property income move with jobs and output.",
        "pct",
        "Statistics Canada national accounts",
        (5, 5),
        "Seasonally Adjusted",
        "Quarterly",
    ),
)
STATCAN_SERIES += (
    StatcanSeries(
        "STATCAN_EI_CLAIMS",
        1992295,
        "14-10-0005-01",
        "Employment insurance claims received, initial and renewal, seasonally adjusted",
        "Number",
        0,
        "ca_employment_insurance_claims",
        "labour",
        "count",
        None,
        "leading",
        "People claim soon after losing work, before the unemployment rate has fully moved.",
        "pct",
        "Statistics Canada Employment Insurance Statistics",
        (2, 28),
        "Seasonally Adjusted",
    ),
)
STATCAN_BY_ID = {s.id: s for s in STATCAN_SERIES}
