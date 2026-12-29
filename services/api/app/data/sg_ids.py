"""Singapore series from the Department of Statistics Table Builder (SingStat).

SingStat distributes the tables of Singapore's producers: its own (national accounts, prices,
balance of payments, retail sales), the Monetary Authority (MAS: money, bank loans, bond yields),
the Ministry of Manpower (vacancies), the Accountant-General (government finance and debt), the
Urban Redevelopment Authority (office prices) and the Economic Development Board (industrial
production, business expectations). Every row was read at the source on 24 Dec 2026. `release` is
(months after the period's first month, day), dated late (rule 9). Terms: Singapore Open Data
Licence v1.0, read 24 Dec 2026, commercial use allowed (docs/licence-register.md).
"""

from dataclasses import dataclass
from typing import Literal

SG_COUNTRY = "SG"
_SGD = "Millions of Singapore dollars"
_SA, _NSA = "Seasonally Adjusted", "Not Seasonally Adjusted"
Dimension = Literal[
    "growth", "inflation", "labour", "policy", "external", "fiscal", "markets", "housing"
]


@dataclass(frozen=True)
class SgSeries:
    id: str
    table: str
    row: str  # the row number in the table
    title: str
    units: str
    concept: str
    dimension: Dimension
    unit_kind: str
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]
    release_name: str
    release: tuple[int, int]
    frequency: Literal["Monthly", "Quarterly"]
    adjustment: str
    # (table, row) of the producer's discontinued table that holds the earlier periods. The join
    # is a registered break (rule 42).
    earlier: tuple[str, str] | None = None

    @property
    def currency(self) -> str | None:
        return "SGD" if self.unit_kind == "amount_currency" else None


_GDP = "SingStat national accounts"
_CPI = "SingStat consumer price index"
_BOP = "SingStat balance of payments"
_IIP = "SingStat international investment position"
_RETAIL = "SingStat retail sales index"
_YIELDS = "MAS government securities yields (via SingStat)"
_TRADE = "Trade follows demand at home and abroad with a lag."
_INCOME = "Income flows follow past investment and trade."
_STOCK = "Positions build up from past flows and prices."
_RATE = "Bond yields move ahead of growth and policy."


def _bop(sid: str, row: str, title: str, concept: str, reason: str = _TRADE) -> SgSeries:
    return SgSeries(
        sid, "M060171", row, title, _SGD, concept, "external", "amount_currency", "lagging",
        reason, "pct" if concept.endswith(("exports", "imports")) else "diff", _BOP, (4, 28),
        "Quarterly", _NSA,
    )  # fmt: skip


def _iip(sid: str, row: str, title: str, concept: str) -> SgSeries:
    return SgSeries(
        sid, "M060241", row, title, _SGD, concept, "external", "amount_currency", "lagging",
        _STOCK, "diff" if row == "1" else "pct", _IIP, (5, 30), "Quarterly", _NSA,
    )  # fmt: skip


SG_SERIES: tuple[SgSeries, ...] = (
    SgSeries(
        "SINGSTAT_REAL_GDP", "M014812", "1",
        "Gross domestic product in chained (2015) dollars", _SGD, "real_gdp", "growth",
        "amount_currency", "coincident", "Output is the cycle itself.", "pct", _GDP, (4, 28),
        "Quarterly", _SA,
    ),
    SgSeries(
        "SINGSTAT_REAL_CONSUMPTION", "M014812", "1.1",
        "Private consumption expenditure in chained (2015) dollars", _SGD,
        "real_consumer_spending", "growth", "amount_currency", "coincident",
        "Households spend as the cycle runs.", "pct", _GDP, (4, 28), "Quarterly", _SA,
    ),
    SgSeries(
        "SINGSTAT_TRADE_BALANCE", "M014871", "1.5",
        "Net exports of goods and services at current prices", _SGD, "trade_balance", "external",
        "amount_currency", "lagging", _TRADE, "diff", _GDP, (4, 28), "Quarterly", _NSA,
    ),
    SgSeries(
        "SINGSTAT_CPI", "M213752", "1", "Consumer price index, all items",
        "Index 2024=100", "consumer_prices", "inflation", "index", "lagging",
        "Prices follow demand and costs with a lag.", "pct", _CPI, (1, 26), "Monthly", _SA,
    ),
    SgSeries(
        "SINGSTAT_CORE_CPI", "M213891", "1", "MAS core inflation measure, index",
        "Index 2024=100", "core_consumer_prices", "inflation", "index", "lagging",
        "Underlying prices follow demand and costs with a lag.", "pct", _CPI, (1, 26),
        "Monthly", _NSA,
    ),
    SgSeries(
        "SINGSTAT_SERVICES_CPI", "M213891", "2", "Services inflation measure, index",
        "Index 2024=100", "services_prices", "inflation", "index", "lagging",
        "Services prices follow wages and are slow to turn.", "pct", _CPI, (1, 26), "Monthly",
        _NSA,
    ),
    SgSeries(
        "SINGSTAT_PRODUCER_PRICES", "M213431", "1",
        "Singapore manufactured products price index, overall items", "Index 2023=100",
        "industrial_producer_prices", "inflation", "index", "leading",
        "Factory prices move before shop prices.", "pct",
        "SingStat manufactured products price index", (2, 2), "Monthly", _NSA,
    ),
    SgSeries(
        "SINGSTAT_INDUSTRIAL_PRODUCTION", "M355352", "1", "Index of industrial production, total",
        "Index 2025=100", "industrial_production", "growth", "index", "coincident",
        "Factories adjust output as orders arrive.", "pct",
        "EDB index of industrial production (via SingStat)", (1, 28), "Monthly", _SA,
    ),
    SgSeries(
        "SINGSTAT_RETAIL_VOLUME", "M602202", "1",
        "Retail sales index in chained volume terms, total", "Index 2025=100",
        "retail_trade_volume", "growth", "index", "coincident",
        "Households spend as the cycle runs.", "pct", _RETAIL, (2, 8), "Monthly", _SA,
    ),
    SgSeries(
        "SINGSTAT_RETAIL_SALES", "M602122", "1", "Retail sales index at current prices, total",
        "Index 2025=100", "retail_food_services_sales", "growth", "index", "coincident",
        "Households spend as the cycle runs.", "pct", _RETAIL, (2, 8), "Monthly", _SA,
    ),
    SgSeries(
        "SINGSTAT_JOB_VACANCIES", "M184071", "1", "Job vacancies, total, end of period",
        "Number", "job_openings", "labour", "count", "leading",
        "Firms post or pull vacancies before they change staff.", "pct",
        "MOM job vacancies (via SingStat)", (5, 23), "Quarterly", _NSA,
    ),
    SgSeries(
        "SINGSTAT_UNIT_LABOUR_COST", "M183742", "1", "Unit labour cost index, overall economy",
        "Index 2015=100", "unit_labour_costs", "inflation", "index", "lagging",
        "Labour costs per unit rise late in an upturn.", "pct", "SingStat unit labour cost",
        (4, 28), "Quarterly", _SA,
    ),
    SgSeries(
        "SINGSTAT_BUSINESS_EXPECTATIONS", "M250142", "1",
        "Manufacturers' general business expectations for the next 6 months, net balance",
        "Percent", "business_confidence", "growth", "rate_percent", "leading",
        "Firms' expectations turn before their output does.", "diff",
        "EDB business expectations survey (via SingStat)", (4, 4), "Quarterly", _SA,
    ),
    _bop("SINGSTAT_CURRENT_ACCOUNT", "1.1", "Current account balance", "current_account"),
    _bop("SINGSTAT_GOODS_BALANCE", "1.1.1", "Goods balance", "merchandise_trade_balance"),
    _bop("SINGSTAT_GOODS_EXPORTS", "1.1.1.1", "Exports of goods", "goods_exports"),
    _bop("SINGSTAT_GOODS_IMPORTS", "1.1.1.2", "Imports of goods", "goods_imports"),
    _bop("SINGSTAT_SERVICES_BALANCE", "1.1.2", "Services balance", "services_balance"),
    _bop("SINGSTAT_SERVICES_EXPORTS", "1.1.2.1", "Exports of services", "services_exports"),
    _bop("SINGSTAT_SERVICES_IMPORTS", "1.1.2.2", "Imports of services", "services_imports"),
    _bop(
        "SINGSTAT_PRIMARY_INCOME", "1.1.3", "Primary income balance", "primary_income_balance",
        _INCOME,
    ),
    _bop(
        "SINGSTAT_SECONDARY_INCOME", "1.1.4", "Secondary income balance",
        "secondary_income_balance", _INCOME,
    ),
    _iip(
        "SINGSTAT_NIIP", "1", "Net international investment position",
        "net_international_investment_position",
    ),
    _iip("SINGSTAT_EXTERNAL_ASSETS", "1.1", "External assets", "external_assets"),
    _iip("SINGSTAT_EXTERNAL_LIABILITIES", "1.2", "External liabilities", "external_liabilities"),
    SgSeries(
        "SINGSTAT_M3", "M701111", "1", "Money supply M3, end of period", _SGD, "money_supply",
        "policy", "amount_currency", "leading", "Money growth leads spending.", "pct",
        "MAS money supply (via SingStat)", (2, 2), "Monthly", _NSA, ("M920281", "1"),
    ),
    SgSeries(
        "SINGSTAT_BUSINESS_LOANS", "M701091", "1.1",
        "Commercial banks' loans to resident businesses, end of period", _SGD, "business_loans",
        "policy", "amount_currency", "lagging", "Loans keep growing late into an upturn.", "pct",
        "MAS commercial bank loans (via SingStat)", (2, 2), "Monthly", _NSA,
    ),
    SgSeries(
        "SINGSTAT_YIELD_2Y", "M700071", "13", "2-year government bond yield, end of month",
        "Percent", "yield_2y", "markets", "rate_percent", "leading", _RATE, "diff", _YIELDS,
        (1, 16), "Monthly", _NSA,
    ),
    SgSeries(
        "SINGSTAT_YIELD_10Y", "M700071", "15", "10-year government bond yield, end of month",
        "Percent", "yield_10y", "markets", "rate_percent", "leading", _RATE, "diff", _YIELDS,
        (1, 16), "Monthly", _NSA,
    ),
    SgSeries(
        "SINGSTAT_BUDGET_BALANCE", "M130621", "1", "Government cash surplus or deficit", _SGD,
        "budget_balance", "fiscal", "amount_currency", "lagging",
        "Tax receipts follow income and spending.", "diff",
        "Accountant-General government finance (via SingStat)", (2, 2), "Monthly", _NSA,
    ),
    SgSeries(
        "SINGSTAT_GOVERNMENT_DEBT", "M130181", "1", "Total government debt, end of period", _SGD,
        "government_debt_outstanding", "fiscal", "amount_currency", "lagging", _STOCK, "pct",
        "Accountant-General government debt (via SingStat)", (4, 28), "Quarterly", _NSA,
    ),
    # The BIS serves this same index rebased to 2010 = 100: 114 of 114 shared quarters differ by one
    # constant factor (0.75259), checked 24 Dec 2026. This is the producer's own, longer copy.
    SgSeries(
        "SINGSTAT_HOME_PRICES", "M212261", "1",
        "Private residential property price index (public HDB homes not included)",
        "Index 2009Q1=100", "residential_property_prices", "housing", "index", "leading",
        "Housing is the most rate-sensitive part of spending, so it turns before the economy.",
        "pct", "URA property price index (via SingStat)", (3, 28), "Quarterly", _NSA,
    ),
    SgSeries(
        "SINGSTAT_OFFICE_PRICES", "M210641", "2", "Price index of office space, Central Region",
        "Index 1998Q4=100", "commercial_property_prices", "growth", "index", "lagging",
        "Property prices follow rents and credit.", "pct",
        "URA property price index (via SingStat)", (3, 28), "Quarterly", _NSA,
    ),
    *(
        SgSeries(
            f"SINGSTAT_{flow}_VOLUME", "M451482", row,
            f"Merchandise {flow.lower()}s at 2023 prices, seasonally adjusted",
            "Millions of Singapore dollars, 2023 prices", f"goods_{flow.lower()}_volume",
            "external", "amount_currency", "coincident", reason, "pct",
            "SingStat merchandise trade", (1, 21), "Monthly", _SA,
        )
        for flow, row, reason in (
            ("EXPORT", "3", "Goods shipped abroad move with foreign demand in the same period."),
            ("IMPORT", "2", "Goods bought from abroad move with domestic demand at the time."),
        )
    ),
)  # fmt: skip
SG_BY_ID = {s.id: s for s in SG_SERIES}
