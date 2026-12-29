"""New Zealand series from Stats NZ's release files.

Every reference was read at the source on 24 Dec 2026. The balance of payments file names its rows
by code only; the codes were confirmed by adding them up: in 2026 Q3 goods (-4,932) and services
(-1,655) make the unadjusted `S06AC20000000D1` (-6,587), and the income balances (-2,590, -157)
make `S06AC300000000D` (-9,334); `S06SC...` are the adjusted versions. `release` is (months after
the period's first month, day), dated late (rule 9). Terms: CC BY 4.0 (docs/licence-register.md).

The Reserve Bank's robots.txt bars AI agents by name, so its tables were not read; yields and money
come from the OECD (through FRED) and the IMF.
"""

from dataclasses import dataclass
from typing import Literal

NZ_COUNTRY = "NZ"
_NZD = "Millions of New Zealand dollars"
_SA, _NSA = "Seasonally Adjusted", "Not Seasonally Adjusted"


@dataclass(frozen=True)
class NzSeries:
    id: str
    file: str  # the release file's name before its month; `*` stands for the month and year
    reference: str
    title: str
    units: str
    concept: str
    dimension: Literal["growth", "inflation", "labour", "external", "housing", "fiscal", "policy"]
    unit_kind: str
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]
    release_name: str
    release: tuple[int, int]
    frequency: Literal["Monthly", "Quarterly"]
    adjustment: str
    member: str = ""  # text in the name of the CSV inside the ZIP
    over: str = ""  # the value is `reference` as a percent of this reference

    @property
    def currency(self) -> str | None:
        return "NZD" if self.unit_kind == "amount_currency" else None


_GDP_FILE, _GDP = "gross-domestic-product", "Stats NZ gross domestic product"
_BOP_FILE = "balance-of-payments-and-international-investment-position"
_BOP = "Stats NZ balance of payments"
_RETAIL_FILE, _RETAIL = "retail-trade-survey", "Stats NZ retail trade survey"
_LABOUR_FILE = "labour-market-statistics"
_PPI_FILE, _PPI = "business-price-indexes", "Stats NZ producers price index"
_SPEND = "Households spend as the cycle runs."
_TRADE = "Trade follows demand at home and abroad with a lag."

NZ_SERIES: tuple[NzSeries, ...] = (
    NzSeries(
        "STATSNZ_REAL_GDP", _GDP_FILE, "SNEQ.SG02RSC00B15",
        "Gross domestic product, expenditure measure, chain volume", _NZD, "real_gdp", "growth",
        "amount_currency", "coincident", "Output is the cycle itself.", "pct", _GDP, (5, 23),
        "Quarterly", _SA,
    ),
    NzSeries(
        "STATSNZ_REAL_CONSUMPTION", _GDP_FILE, "SNEQ.SG02RSC30P30E",
        "Final consumption expenditure of households, chain volume", _NZD,
        "real_consumer_spending", "growth", "amount_currency", "coincident", _SPEND, "pct", _GDP,
        (5, 23), "Quarterly", _SA,
    ),
    NzSeries(
        "STATSNZ_MANUFACTURING_OUTPUT", _GDP_FILE, "SNEQ.SG01RSC02B01B01",
        "Gross domestic product, production measure, manufacturing, chain volume", _NZD,
        "industrial_production", "growth", "amount_currency", "coincident",
        "Factories adjust output as orders arrive.", "pct", _GDP, (5, 23), "Quarterly", _SA,
    ),
    NzSeries(
        "STATSNZ_UNEMPLOYMENT_RATE", _LABOUR_FILE, "HLFQ.S1F3S",
        "Unemployment rate, both sexes, household labour force survey", "Percent",
        "unemployment_rate", "labour", "rate_percent", "lagging",
        "Employers hire and fire after output has already turned.", "diff",
        "Stats NZ labour market statistics", (4, 8), "Quarterly", _SA, "lms-",
    ),
    NzSeries(
        "STATSNZ_EMPLOYMENT", _LABOUR_FILE, "HLFQ.S1A3S",
        "Persons employed, both sexes, household labour force survey", "Thousands of persons",
        "employment", "labour", "count", "lagging",
        "Employers hire and fire after output has already turned.", "pct",
        "Stats NZ labour market statistics", (4, 8), "Quarterly", _SA, "lms-",
    ),
    NzSeries(
        "STATSNZ_LABOUR_COST", _LABOUR_FILE, "LCIQ.SG53Z9",
        "Labour cost index, all salary and wage rates, all sectors and industries",
        "Index 2009 Q2=1000", "employment_cost_index", "labour", "index", "lagging",
        "Pay is set by contracts that follow prices and hiring.", "pct",
        "Stats NZ labour cost index", (4, 8), "Quarterly", _NSA, "lci-",
    ),
    NzSeries(
        "STATSNZ_PRODUCER_PRICES", _PPI_FILE, "PPIQ.SQU900000",
        "Producers price index, outputs, all industries", "Index 2010 Q4=1000",
        "producer_prices", "inflation", "index", "leading",
        "Producers' prices move before shop prices.", "pct", _PPI, (4, 22), "Quarterly", _NSA,
    ),
    NzSeries(
        "STATSNZ_MANUFACTURING_PRICES", _PPI_FILE, "PPIQ.SQUCC0000",
        "Producers price index, outputs, manufacturing", "Index 2010 Q4=1000",
        "industrial_producer_prices", "inflation", "index", "leading",
        "Factory prices move before shop prices.", "pct", _PPI, (4, 22), "Quarterly", _NSA,
    ),
    NzSeries(
        "STATSNZ_RETAIL_VOLUME", _RETAIL_FILE, "RTTQ.SF91KS",
        "Retail sales, all industries, constant prices", _NZD, "retail_trade_volume", "growth",
        "amount_currency", "coincident", _SPEND, "pct", _RETAIL, (4, 26), "Quarterly", _SA,
    ),
    NzSeries(
        "STATSNZ_RETAIL_SALES", _RETAIL_FILE, "RTTQ.SF91CS",
        "Retail sales, all industries, current prices", _NZD, "retail_food_services_sales",
        "growth", "amount_currency", "coincident", _SPEND, "pct", _RETAIL, (4, 26), "Quarterly",
        _SA,
    ),
    NzSeries(
        "STATSNZ_WHOLESALE_SALES", "wholesale-trade-survey", "WTSQ.SFZ1CS",
        "Wholesale sales, total wholesaling, current prices", _NZD, "wholesale_sales", "growth",
        "amount_currency", "coincident", "Wholesalers sell what shops and factories order.",
        "pct", "Stats NZ wholesale trade survey", (5, 12), "Quarterly", _SA,
    ),
    NzSeries(
        "STATSNZ_DWELLING_CONSENTS", "building-consents-issued", "BLDM.SW01100A1",
        "New dwellings consented, number", "Number", "building_permits", "housing", "count",
        "leading", "Consents are given before building starts.", "pct",
        "Stats NZ building consents issued", (2, 5), "Monthly", _NSA, "institutional control",
    ),
    NzSeries(
        "STATSNZ_CAR_REGISTRATIONS", "transport-vehicle-registrations", "TPTM.S22IZ",
        "Cars registered for the first time in New Zealand, new and used imports", "Number",
        "auto_dealer_sales", "growth", "count", "leading",
        "Cars are the first big purchase households put off.", "pct",
        "Stats NZ vehicle registrations", (2, 28), "Monthly", _NSA,
    ),
    NzSeries(
        "STATSNZ_CURRENT_ACCOUNT", _BOP_FILE, "BOPQ.S06SC300000000D", "Current account balance",
        _NZD, "current_account", "external", "amount_currency", "lagging", _TRADE, "diff", _BOP,
        (5, 20), "Quarterly", _SA,
    ),
    NzSeries(
        "STATSNZ_TRADE_BALANCE", _BOP_FILE, "BOPQ.S06SC20000000D1",
        "Balance on goods and services", _NZD, "trade_balance", "external", "amount_currency",
        "lagging", _TRADE, "diff", _BOP, (5, 20), "Quarterly", _SA,
    ),
    NzSeries(
        "STATSNZ_CURRENT_ACCOUNT_GDP", _BOP_FILE, "BOPQ.S06AR00CABTOGDP",
        "Current account balance, year ended in the quarter, percent of GDP", "Percent of GDP",
        "current_account_to_gdp", "external", "ratio", "lagging", _TRADE, "diff", _BOP, (5, 20),
        "Quarterly", _NSA,
    ),
)  # fmt: skip
NZ_SERIES = (
    *NZ_SERIES,
    NzSeries(
        "STATSNZ_GOVERNMENT_INTEREST",
        "na-isal-*-institutional-sector-accounts",
        "SNEQ.SG04SD041P00S310",
        "Interest payable, central government",
        "Millions of New Zealand dollars",
        "government_interest_expense",
        "fiscal",
        "amount_currency",
        "lagging",
        "Interest costs follow past borrowing and rates.",
        "pct",
        "Stats NZ national accounts: income, saving, assets and liabilities",
        (8, 28),
        "Quarterly",
        "Seasonally Adjusted",
        "",
    ),
    NzSeries(
        "STATSNZ_OPERATING_SURPLUS",
        "na-isal-*-institutional-sector-accounts",
        "SNEQ.SG04SB021G00S100",
        "Gross operating surplus, non-financial businesses",
        "Millions of New Zealand dollars",
        "nz_operating_surplus",
        "growth",
        "amount_currency",
        "coincident",
        "Company earnings move with output.",
        "pct",
        "Stats NZ national accounts: income, saving, assets and liabilities",
        (8, 28),
        "Quarterly",
        "Seasonally Adjusted",
        "",
    ),
    NzSeries(
        "STATSNZ_BUSINESS_DEBT",
        "na-isal-*-institutional-sector-accounts",
        "SNEQ.SG07ALE00000AFL0400S100",
        "Loans owed by non-financial businesses",
        "Millions of New Zealand dollars",
        "nz_business_debt",
        "policy",
        "amount_currency",
        "lagging",
        "Lending follows output and confirms the cycle after it has turned.",
        "pct",
        "Stats NZ national accounts: income, saving, assets and liabilities",
        (8, 28),
        "Quarterly",
        "Not Seasonally Adjusted",
        "",
    ),
    NzSeries(
        "STATSNZ_HOUSEHOLD_DEBT",
        "na-isal-*-institutional-sector-accounts",
        "SNEQ.SG07ALE00000AFL0400S500",
        "Loans owed by households, mortgages included",
        "Millions of New Zealand dollars",
        "nz_household_debt",
        "policy",
        "amount_currency",
        "lagging",
        "Lending follows output and confirms the cycle after it has turned.",
        "pct",
        "Stats NZ national accounts: income, saving, assets and liabilities",
        (8, 28),
        "Quarterly",
        "Not Seasonally Adjusted",
        "",
    ),
    NzSeries(
        "STATSNZ_HOUSEHOLD_INCOME",
        "na-isal-*-institutional-sector-accounts",
        "SNEQ.SG04SB05GR00S500",
        "Total income receivable, households",
        "Millions of New Zealand dollars",
        "nz_household_income",
        "growth",
        "amount_currency",
        "coincident",
        "Household income moves with output and jobs.",
        "pct",
        "Stats NZ national accounts: income, saving, assets and liabilities",
        (8, 28),
        "Quarterly",
        "Seasonally Adjusted",
        "",
    ),
    NzSeries(
        "STATSNZ_RESIDENTIAL_WORK",
        "value-of-building-work-put-in-place",
        "BASQ.SATZ1000A1A",
        "Value of building work put in place, new homes",
        "Thousands of New Zealand dollars",
        "nz_residential_work",
        "housing",
        "amount_currency",
        "coincident",
        "Building work follows the consents given before it.",
        "pct",
        "Stats NZ value of building work put in place",
        (5, 12),
        "Quarterly",
        "Not Seasonally Adjusted",
        "",
    ),
    NzSeries(
        "STATSNZ_FACTORY_SALES",
        "economic-survey-of-manufacturing",
        "MFGQ.SFZ1CS",
        "Manufacturing sales, current prices",
        "Millions of New Zealand dollars",
        "nz_factory_sales",
        "growth",
        "amount_currency",
        "coincident",
        "Factories sell as demand runs.",
        "pct",
        "Stats NZ economic survey of manufacturing",
        (5, 12),
        "Quarterly",
        "Seasonally Adjusted",
        "",
    ),
    NzSeries(
        "STATSNZ_LTU_SHARE",
        "labour-market-statistics",
        "HLFQ.SWD3SH",
        "Unemployed for over a year, share of all unemployed",
        "Percent of unemployed persons",
        "nz_long_term_unemployment",
        "labour",
        "ratio",
        "lagging",
        "Spells lengthen well after a downturn starts and shorten late.",
        "diff",
        "Stats NZ labour market statistics",
        (4, 8),
        "Quarterly",
        "Not Seasonally Adjusted",
        "lms-",
        over="HLFQ.SWD3SZ",
    ),
    NzSeries(
        "STATSNZ_NONTRADABLE_PRICES",
        "consumers-price-index-*-tradeables-and-non-tradeables",
        "CPIQ.SE9NS6500",
        "Consumers price index, non-tradables",
        "Index",
        "nz_nontradable_prices",
        "inflation",
        "index",
        "lagging",
        "Services prices follow wages and demand with a lag.",
        "pct",
        "Stats NZ consumers price index",
        (3, 28),
        "Quarterly",
        "Not Seasonally Adjusted",
        "",
    ),
    # Goods trade volumes, 29 Dec 2026: the producer before the WTO (rule 38).
    NzSeries(
        "STATSNZ_EXPORT_VOLUME",
        "overseas-trade-indexes",
        "OTVQ.SES2E91S",
        "Overseas trade indexes, exports volume, seasonally adjusted",
        "Index June 2002 quarter=1000",
        "goods_export_volume",
        "external",
        "index",
        "coincident",
        "Goods shipped abroad move with foreign demand in the same period.",
        "pct",
        "Stats NZ overseas trade indexes",
        (5, 8),
        "Quarterly",
        "Seasonally Adjusted",
    ),
    NzSeries(
        "STATSNZ_IMPORT_VOLUME",
        "overseas-trade-indexes",
        "OTVQ.SIS2I91S",
        "Overseas trade indexes, imports volume, seasonally adjusted",
        "Index June 2002 quarter=1000",
        "goods_import_volume",
        "external",
        "index",
        "coincident",
        "Goods bought from abroad move with domestic demand in the same period.",
        "pct",
        "Stats NZ overseas trade indexes",
        (5, 8),
        "Quarterly",
        "Seasonally Adjusted",
    ),
)
NZ_BY_ID = {s.id: s for s in NZ_SERIES}
