"""Australia series from the Australian Bureau of Statistics (ABS) data API and the Reserve Bank
of Australia (RBA) statistical tables. Licences read 18 Dec 2026: both are Creative Commons
Attribution 4.0 (see `app/connectors/abs_api.py`, `app/connectors/rba_csv.py`).

An ABS series is one `flow` and `key` (dimension codes, in the flow's order), found by reading
the API's own structure on 18 Dec 2026; the unit multiplier is checked on every load. Release
dates are `release = (months after the period's first month, day of that month)`, dated late
(rule 9) from the latest period each flow had on 18 Dec 2026; the ABS release calendar has not
been read, so each is a recorded assumption to confirm (rule 12), and no release clock time is
declared (it would be a guess).
"""

from dataclasses import dataclass
from datetime import date
from typing import Literal

AU_COUNTRY = "AU"
Dimension = Literal[
    "growth", "inflation", "labour", "policy", "external", "fiscal", "housing", "markets"
]
Cycle = Literal["leading", "coincident", "lagging"]


@dataclass(frozen=True)
class AbsSegment:
    flow: str
    key: str
    start: date
    stop: date  # exclusive
    release: tuple[int, int]


@dataclass(frozen=True)
class GfsSpec:
    """Where a series sits in the ABS Government Finance Statistics workbooks: the file code
    (`55120DO<code>`), the table's title, the row (every label the ABS has used for it) and, for
    a balance-sheet matrix, the column. A series is read from the releases whose financial year
    starts in `first..last` (the ABS changed its tables and row names over time)."""

    code: str
    table: str
    rows: tuple[str, ...]
    column: str = ""  # "" for a time-series table (a value per financial year)
    first: int = 2007
    last: int = 9999


@dataclass(frozen=True)
class AbsSeries:
    id: str
    flow: str
    key: str
    title: str
    units: str
    scale: int
    concept: str
    dimension: Dimension
    unit_kind: str
    currency: str | None
    cycle: Cycle
    cycle_reason: str
    change: Literal["pct", "diff"]
    release_name: str
    release: tuple[int, int]
    adjustment: str
    frequency: Literal["Monthly", "Quarterly", "Annual"] = "Quarterly"
    # A measure the ABS publishes in successive products: (flow, key, first period, period it
    # stops before, release). Each period is taken from exactly one segment, so the result is one
    # series with no overlap and no derived value (rules 16 and 38).
    segments: tuple["AbsSegment", ...] = ()
    gfs: tuple[GfsSpec, ...] = ()  # annual Excel tables, not the data API


@dataclass(frozen=True)
class RbaSeries:
    id: str
    table: str  # the CSV's name under /statistics/tables/csv/
    code: str  # the table's Series ID
    title: str
    units: str
    concept: str
    dimension: Dimension
    unit_kind: str
    currency: str | None
    cycle: Cycle
    cycle_reason: str
    change: Literal["pct", "diff"]
    release_name: str
    release: tuple[int, int] | None  # None: daily, dated the next business day
    adjustment: str
    frequency: Literal["Daily", "Monthly"]
    history: str = ""  # a retired RBA .xls file that carries the same series before the table


_AUD_M = "Millions of Australian dollars"
_NSA, _SA = "Not Seasonally Adjusted", "Seasonally Adjusted"
_BOP = "ABS Balance of Payments"
_IIP = "ABS International Investment Position"
_BI = "ABS Business Indicators"
_NA = "ABS Australian National Accounts"
_CPI = "ABS Consumer Price Index"


def _abs(*args: object, **kw: object) -> AbsSeries:
    return AbsSeries(*args, **kw)  # type: ignore[arg-type]


_CW_OPERATING = "Commonwealth General Government Operating Statement"
_CW_BALANCE = "Commonwealth General Government Balance Sheet"
_DEBT_GROSS = "Matrix of gross public sector debt"
_DEBT_PCT = "net public sector debt and other liabilities as a percentage of GDP"
_NATIONAL = "National general government"

ABS_SERIES: tuple[AbsSeries, ...] = (
    _abs(
        "ABS_REAL_GDP", "ANA_AGG", "M1.GPM.20.AUS.Q",
        "Gross domestic product, chain volume measures, seasonally adjusted",
        "Millions of Australian dollars, chain volume measures", 6, "real_gdp", "growth",
        "amount_currency", "AUD", "coincident", "Output is the cycle itself.", "pct", _NA,
        (5, 10), _SA,
    ),
    _abs(
        "ABS_EMPLOYMENT", "LF", "M3.3.1599.20.AUS.M",
        "Employed persons, seasonally adjusted", "Thousands of persons", 3, "employment",
        "labour", "count", None, "coincident",
        "Employment moves with output as firms hire and shed workers.", "pct",
        "ABS Labour Force", (1, 22), _SA, "Monthly",
    ),
    _abs(
        "ABS_JOB_VACANCIES", "JV", "M1.7.TOT.20.AUS.Q",
        "Job vacancies, all industries, private and public, seasonally adjusted",
        "Thousands", 3, "job_openings", "labour", "count", None, "leading",
        "Firms post vacancies before they hire.", "pct", "ABS Job Vacancies", (5, 1), _SA,
    ),
    _abs(
        "ABS_WAGE_PRICE_INDEX", "WPI", "1.THRPEB.7.TOT.20.AUS.Q",
        "Wage price index, total hourly rates of pay excluding bonuses, private and public, "
        "seasonally adjusted",
        "Index", 0, "employment_cost_index", "inflation", "index", None, "lagging",
        "Pay follows the labour market with a lag.", "pct", "ABS Wage Price Index", (4, 20), _SA,
    ),
    _abs(
        "ABS_CURRENT_ACCOUNT", "BOP", "1.100.20.Q", "Current account balance, seasonally adjusted",
        _AUD_M, 6, "current_account", "external", "amount_currency", "AUD", "coincident",
        "Trade and income flows follow the cycle at home and abroad.", "diff", _BOP, (5, 10), _SA,
    ),
    _abs(
        "ABS_TRADE_BALANCE", "BOP", "1.130.20.Q",
        "Balance on goods and services, seasonally adjusted", _AUD_M, 6, "trade_balance",
        "external", "amount_currency", "AUD", "coincident",
        "Exports and imports move with demand at home and abroad.", "diff", _BOP, (5, 10), _SA,
    ),
    _abs(
        "ABS_IIP_ASSETS", "IIP", "6.1200A.TOT.TOT.T.700.10.Q",
        "International investment position, total foreign assets, end of period (shown negative)",
        _AUD_M, 6, "external_assets", "external", "amount_currency", "AUD", "lagging",
        "Foreign holdings build up over years, with the cycle and the exchange rate.", "diff",
        _IIP, (5, 10), _NSA,
    ),
    _abs(
        "ABS_IIP_LIABILITIES", "IIP", "6.1250A.TOT.TOT.T.700.10.Q",
        "International investment position, total foreign liabilities, end of period",
        _AUD_M, 6, "external_liabilities", "external", "amount_currency", "AUD", "lagging",
        "Foreign claims build up over years, with the cycle and the exchange rate.", "diff",
        _IIP, (5, 10), _NSA,
    ),
    _abs(
        "ABS_NET_IIP", "IIP", "6.1300A.TOT.TOT.T.700.10.Q",
        "Net international investment position, end of period (positive is a net liability)",
        _AUD_M, 6, "net_international_investment_position", "external", "amount_currency",
        "AUD", "lagging", "The net position moves slowly with the current account.", "diff",
        _IIP, (5, 10), _NSA,
    ),
    _abs(
        "ABS_CORPORATE_PROFITS", "QBIS", "M7.CUR.TOT.TOT.20.AUS.Q",
        "Company gross operating profits, all industries, current prices, seasonally adjusted",
        _AUD_M, 6, "corporate_profits", "growth", "amount_currency", "AUD", "coincident",
        "Profits follow sales and costs as the cycle runs.", "pct", _BI, (5, 10), _SA,
    ),
    _abs(
        "ABS_WHOLESALE_SALES", "QBIS", "M1.CUR.F.TOT.20.AUS.Q",
        "Sales, wholesale trade, current prices, seasonally adjusted", _AUD_M, 6,
        "wholesale_sales", "growth", "amount_currency", "AUD", "coincident",
        "Distributors sell as retailers and factories order: sales follow the cycle.", "pct",
        _BI, (5, 10), _SA,
    ),
    _abs(
        "ABS_HOUSING_STARTS", "BUILDING_ACTIVITY", "M6.AUS.CUR.TOT.9.100.10.Q",
        "Dwelling units commenced, total residential, all sectors", "Number", 0,
        "housing_starts", "housing", "count", None, "leading",
        "Builders start homes ahead of the spending and jobs they bring.", "pct",
        "ABS Building Activity", (6, 20), _NSA,
    ),
    _abs(
        "ABS_BUILDING_APPROVALS", "BA_GCCSA", "1.1.9.TOT.100.10.AUS.M",
        "Building approvals, number of dwelling units, total residential, all sectors",
        "Number", 0, "building_permits", "growth", "count", None, "leading",
        "Approvals come before construction and the jobs it brings.", "pct",
        "ABS Building Approvals", (2, 10), _NSA, "Monthly",
    ),
    _abs(
        "ABS_RETAIL_TURNOVER", "HSI_RETAIL_TURNOVER", "13.AUS.20.CUR.20.M",
        "Retail turnover, total retailing, current prices, seasonally adjusted", _AUD_M, 6,
        "retail_food_services_sales", "growth", "amount_currency", "AUD", "coincident",
        "Households spend as the cycle runs.", "pct", "ABS Household Spending Indicator",
        (2, 10), _SA, "Monthly",
    ),
    _abs(
        "ABS_HOUSEHOLD_CONSUMPTION", "ANA_EXP", "VCH.FCE.PHS.20.AUS.Q",
        "Household final consumption expenditure, chain volume measures, seasonally adjusted",
        "Millions of Australian dollars, chain volume measures", 6, "real_consumer_spending",
        "growth", "amount_currency", "AUD", "coincident", "Households spend as the cycle runs.",
        "pct", _NA, (5, 10), _SA,
    ),
    _abs(
        "ABS_PRODUCER_PRICES", "PPI_FD", "1.TOT.TOT.TOTXE.Q",
        "Producer price index, final demand, total (excluding exports)", "Index", 0,
        "producer_prices", "inflation", "index", None, "coincident",
        "Producer prices follow input costs and demand as the cycle runs.", "pct",
        "ABS Producer Price Indexes", (4, 10), _NSA,
    ),
    _abs(
        "ABS_TRIMMED_MEAN", "CPI_Q", "3.999902.20.50.Q",
        "Consumer price index, trimmed mean, annual change (the ABS's own published percentage "
        "change from the same period a year earlier)",
        "Percentage change", 0, "core_consumer_prices", "inflation", "rate_percent", None,
        "lagging", "Prices follow activity with a lag.", "diff", _CPI, (1, 30), _SA, "Monthly",
        segments=(
            AbsSegment("CPI_Q", "3.999902.20.50.Q", date(1900, 1, 1), date(2025, 4, 1), (4, 5)),
            AbsSegment("CPI", "3.999902.20.50.M", date(2025, 4, 1), date(2100, 1, 1), (1, 30)),
        ),
    ),
    _abs(
        "ABS_SERVICES_CPI", "CPI", "3.104104.10.50.M",
        "Consumer price index, services component, annual change (the ABS's own published "
        "percentage change from the same period a year earlier)",
        "Percentage change", 0, "services_prices", "inflation", "rate_percent", None,
        "lagging", "Services prices follow wages and demand with a lag.", "diff", _CPI, (1, 30),
        _NSA, "Monthly",
        segments=(
            AbsSegment(
                "ABS,CPI,1.1.0", "3.104104.10.50.Q", date(1900, 1, 1), date(2018, 9, 1), (4, 5)
            ),
            AbsSegment("CPI_M", "3.104104.10.50.M", date(2018, 9, 1), date(2025, 4, 1), (1, 30)),
            AbsSegment("CPI", "3.104104.10.50.M", date(2025, 4, 1), date(2100, 1, 1), (1, 30)),
        ),
    ),
    _abs(
        "ABS_REAL_UNIT_LABOUR_COSTS", "ANA_AGG", "M5.RULC_LAB.30.AUS.Q",
        "Real unit labour costs, index, trend", "Index", 0, "au_real_unit_labour_costs",
        "inflation", "index", None, "lagging", "Wages relative to prices follow the cycle.",
        "pct", _NA, (5, 10), "Trend",
    ),
    _abs(
        "ABS_MANUFACTURING_PPI", "PPI", "1.1311001.OUTPUT.Q",
        "Producer price index, manufacturing division, output", "Index", 0,
        "industrial_producer_prices", "inflation", "index", None, "coincident",
        "Factory-gate prices follow input costs and demand as the cycle runs.", "pct",
        "ABS Producer Price Indexes", (4, 10), _NSA,
    ),
    # ANA_IND_GVA and ANA_INC label their values "units" (UNIT_MULT 0) but publish millions: total
    # industry GVA there equals GDP in ANA_AGG (720,867, UNIT_MULT 6), checked 19 Dec 2026.
    _abs(
        "ABS_MANUFACTURING_OUTPUT", "ANA_IND_GVA", "VCH.GPM.SSS.20.C.AUS.Q",
        "Manufacturing gross value added, chain volume measures, seasonally adjusted",
        "Millions of Australian dollars, chain volume measures", 0, "au_manufacturing_output",
        "growth", "amount_currency", "AUD", "coincident", "Output is the cycle itself.", "pct",
        _NA, (5, 10), _SA,
    ),
    _abs(
        "ABS_MINING_OUTPUT", "ANA_IND_GVA", "VCH.GPM.SSS.20.B.AUS.Q",
        "Mining gross value added, chain volume measures, seasonally adjusted",
        "Millions of Australian dollars, chain volume measures", 0, "au_mining_output",
        "growth", "amount_currency", "AUD", "coincident", "Output is the cycle itself.", "pct",
        _NA, (5, 10), _SA,
    ),
    _abs(
        "ABS_COMPENSATION_OF_EMPLOYEES", "ANA_INC", "C.COE.SSS.20.AUS.Q",
        "Total compensation of employees, current prices, seasonally adjusted",
        "Millions of Australian dollars", 0, "au_compensation_of_employees", "growth",
        "amount_currency", "AUD", "coincident", "Labour income moves with jobs and wages.",
        "pct", _NA, (5, 10), _SA,
    ),
    # --- ABS Government Finance Statistics, annual Excel tables (Commonwealth, accrual basis) ---
    _abs(
        "ABS_GFS_NET_LENDING", "", "",
        "Commonwealth general government net lending (+) / borrowing (-), annual (the fiscal "
        "balance on the Government Finance Statistics accrual basis)",
        "Millions of Australian dollars", 0, "budget_balance", "fiscal", "amount_currency",
        "AUD", "lagging", "Fiscal balances and debt follow the cycle (automatic stabilisers).",
        "diff", "ABS Government Finance Statistics", (9, 21), "Not Seasonally Adjusted",
        "Annual", gfs=(GfsSpec("002", _CW_OPERATING, ("GFS net lending(+)/borrowing(-)",)),),
    ),
    _abs(
        "ABS_GFS_INTEREST_EXPENSE", "", "",
        "Commonwealth general government interest expenses, annual (excluding interest on "
        "defined benefit superannuation)",
        "Millions of Australian dollars", 0, "government_interest_expense", "fiscal",
        "amount_currency", "AUD", "lagging",
        "Fiscal balances and debt follow the cycle (automatic stabilisers).", "pct",
        "ABS Government Finance Statistics", (9, 21), "Not Seasonally Adjusted", "Annual",
        gfs=(
            GfsSpec("002", _CW_OPERATING, ("Interest expenses n.e.c.", "Other interest expenses")),
        ),
    ),
    _abs(
        "ABS_GFS_GROSS_DEBT", "", "",
        "Commonwealth general government gross debt (borrowing: debt securities plus loans), "
        "annual, as at 30 June",
        "Millions of Australian dollars", 0, "government_debt_outstanding", "fiscal",
        "amount_currency", "AUD", "lagging",
        "Fiscal balances and debt follow the cycle (automatic stabilisers).", "pct",
        "ABS Government Finance Statistics", (9, 21), "Not Seasonally Adjusted", "Annual",
        gfs=(
            GfsSpec("002", _CW_BALANCE, ("Borrowing",), last=2016),
            GfsSpec("094", _DEBT_GROSS, ("Equals L1",), _NATIONAL, first=2020),
        ),
    ),
    # The one debt line the ABS publishes for every year: the combined line above has none for
    # 2017-18 to 2019-20 (read in its saved workbooks on 29 Dec 2026).
    _abs(
        "ABS_GFS_DEBT_SECURITIES", "", "",
        "Commonwealth general government debt securities on issue, annual, as at 30 June",
        "Millions of Australian dollars", 0, "au_government_debt_securities", "fiscal",
        "amount_currency", "AUD", "lagging",
        "Fiscal balances and debt follow the cycle (automatic stabilisers).", "pct",
        "ABS Government Finance Statistics", (9, 21), "Not Seasonally Adjusted", "Annual",
        gfs=(GfsSpec("002", _CW_BALANCE, ("Debt securities",), first=2017),),
    ),
    _abs(
        "ABS_GFS_NET_DEBT_GDP", "", "",
        "Commonwealth general government net debt (level L2) as a percentage of GDP, "
        "as at 30 June, annual",
        "Percent of GDP", 0, "government_debt_to_gdp", "fiscal", "ratio", None, "lagging",
        "Fiscal balances and debt follow the cycle (automatic stabilisers).", "diff",
        "ABS Government Finance Statistics", (9, 21), "Not Seasonally Adjusted", "Annual",
        gfs=(GfsSpec("094", _DEBT_PCT, ("L2",), _NATIONAL, first=2020),),
    ),
)  # fmt: skip
ABS_BY_ID = {s.id: s for s in ABS_SERIES}

_BN = "Billions of Australian dollars"
_PER = "Percent per annum"
_RBA_D = "RBA monetary and credit aggregates"
RBA_SERIES: tuple[RbaSeries, ...] = (
    RbaSeries(
        "RBA_YIELD_2Y", "f2-data", "FCMYGBAG2D", "Australian Government 2-year bond yield, daily",
        _PER, "yield_2y", "markets", "rate_percent", None, "leading",
        "Bond yields price expected growth and policy before they show in the data.", "diff",
        "RBA capital market yields", None, _NSA, "Daily", "f02dhist",
    ),
    RbaSeries(
        "RBA_YIELD_10Y", "f2-data", "FCMYGBAG10D",
        "Australian Government 10-year bond yield, daily", _PER, "yield_10y", "markets",
        "rate_percent", None, "leading",
        "Bond yields price expected growth and policy before they show in the data.", "diff",
        "RBA capital market yields", None, _NSA, "Daily", "f02dhist",
    ),
    RbaSeries(
        "RBA_BILL_3M", "f1-data", "FIRMMBAB90D",
        "3-month bank accepted bills and negotiable certificates of deposit, daily",
        _PER, "yield_3m", "markets", "rate_percent", None, "leading",
        "Short rates follow the policy rate closely, which leads the cycle.", "diff",
        "RBA money market rates", None, _NSA, "Daily", "f01dhist",
    ),
    RbaSeries(
        "RBA_M3_SA", "d3-data", "DMAM3S", "M3, month-end", _BN, "money_supply", "policy",
        "amount_currency", "AUD", "leading", "Money growth feeds spending and prices with a lag.",
        "pct", _RBA_D, (1, 31), _SA, "Monthly",
    ),
    RbaSeries(
        "RBA_BUSINESS_CREDIT", "d2-data", "DLCACNFBN",
        "Credit to non-financial business, month-end", _BN,
        "business_loans", "policy", "amount_currency", "AUD", "lagging",
        "Firms borrow after they have started to invest and hire.", "pct", _RBA_D, (1, 31),
        _NSA, "Monthly",
    ),
    RbaSeries(
        "RBA_PERSONAL_CREDIT", "d2-data", "DLCACOPN", "Credit to households, other personal, "
        "month-end", _BN, "consumer_credit", "policy", "amount_currency", "AUD", "lagging",
        "Households borrow once their incomes and confidence have risen.", "pct", _RBA_D,
        (1, 31), _NSA, "Monthly",
    ),
    RbaSeries(
        "RBA_GOVERNMENT_SECURITIES", "d4-data", "DSOGSAL",
        "Long-term government securities issued in Australia, outstanding", _BN,
        "government_debt_securities", "fiscal", "amount_currency", "AUD", "lagging",
        "Debt builds up as deficits run over years.", "pct", "RBA debt securities outstanding",
        (1, 31), _NSA, "Monthly",
    ),
    RbaSeries(
        "RBA_CORPORATE_SECURITIES", "d4-data", "DSOLNANC",
        "Long-term securities issued in Australia by non-financial corporations, outstanding",
        _BN, "corporate_debt_securities", "markets", "amount_currency", "AUD", "lagging",
        "Firms borrow in bond markets after their investment plans firm up.", "pct",
        "RBA debt securities outstanding", (1, 31), _NSA, "Monthly",
    ),
    RbaSeries(
        "RBA_FINANCIAL_SECURITIES", "d4-data", "DSOLNAB",
        "Long-term securities issued in Australia by banks and other financial corporations, "
        "outstanding", _BN, "financial_debt_securities", "markets", "amount_currency", "AUD",
        "lagging", "Banks fund lending in bond markets as credit grows.", "pct",
        "RBA debt securities outstanding", (1, 31), _NSA, "Monthly",
    ),
)  # fmt: skip
RBA_BY_ID = {s.id: s for s in RBA_SERIES}
