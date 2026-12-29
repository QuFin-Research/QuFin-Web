"""Hong Kong series from the Census and Statistics Department (C&SD) and the Hong Kong Monetary
Authority (HKMA), the original producers (rule 38).

C&SD compiles GDP, the consumer price indices, the labour force survey and retail sales; each
series is one `freq`/`sv`/`svDesc` selection of a web table, verified on 23 Dec 2026 against the
tables' own rows. The HKMA publishes the interbank rates. `release` is (months after the period's
first month, day), dated late (rule 9). Terms: HKMA, commercial use of the API allowed with the
source named (apidocs.hkma.gov.hk, read 23 Dec 2026). C&SD: no terms page found for the web table
API (23 Dec 2026), recorded in docs/licence-register.md; the series carry the "License" tag.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Literal

HK_COUNTRY = "HK"
CSD_PUBLISHER = "Census and Statistics Department (C&SD)"
HKMA_PUBLISHER = "Hong Kong Monetary Authority (HKMA)"


@dataclass(frozen=True)
class HkSeries:
    id: str
    source: Literal["censtatd", "hkma"]
    locator: str  # C&SD table id, or the HKMA endpoint path
    freq: str  # C&SD frequency code ("Q", "M", "M3M"); empty for the HKMA
    sv: str  # C&SD statistic code, or the HKMA record field
    sv_desc: str
    title: str
    units: str
    concept: str
    dimension: Literal["growth", "inflation", "labour", "policy", "external", "fiscal", "markets"]
    unit_kind: str
    currency: str | None
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]
    release_name: str
    release: tuple[int, int]
    frequency: Literal["Monthly", "Quarterly"]
    adjustment: str = "Not Seasonally Adjusted"
    extra: dict[str, str] = field(default_factory=dict)
    # Earlier periods from the same producer's own releases; the table wins every period it holds.
    older: tuple[tuple[date, float], ...] = ()


_GDP = "C&SD gross domestic product"
_CPI = "C&SD consumer price indices"
_LFS = "C&SD labour force statistics"
_RETAIL = "C&SD retail sales"
_TENDENCY = "C&SD Quarterly Business Tendency Survey"
# Percent better and percent worse, all surveyed sectors, 2009 Q1 to 2011 Q4, from the
# Department's twelve press releases (info.gov.hk, read 26 Dec 2026). The releases for 2012 Q1 to
# 2013 Q1 equal the table. Before 2009 Q1 the releases give words, not percentages.
_BETTER_WORSE = (
    *((6, 59), (11, 47), (20, 28), (30, 17)),
    *((29, 10), (33, 6), (32, 6), (28, 6)),
    *((26, 9), (27, 11), (25, 7), (19, 17)),
)
_SITUATION_BEFORE_2012 = tuple(
    (date(2009 + i // 4, i % 4 * 3 + 1, 1), float(better - worse))
    for i, (better, worse) in enumerate(_BETTER_WORSE)
)
HK_SERIES: tuple[HkSeries, ...] = (
    HkSeries(
        "CSD_REAL_GDP",
        "censtatd",
        "310-31001",
        "Q",
        "CON",
        "HK$ million",
        "Gross domestic product in chained (2024) dollars, quarterly",
        "Millions of Hong Kong dollars",
        "real_gdp",
        "growth",
        "amount_currency",
        "HKD",
        "coincident",
        "Output is the cycle itself.",
        "pct",
        _GDP,
        (4, 20),
        "Quarterly",
    ),
    HkSeries(
        "CSD_CPI",
        "censtatd",
        "510-60001",
        "M",
        "CC_CM_1920",
        "Year-on-year % change",
        "Composite consumer price index, change over 12 months",
        "Percent",
        "consumer_prices",
        "inflation",
        "rate_percent",
        None,
        "lagging",
        "Prices follow demand and costs with a lag.",
        "diff",
        _CPI,
        (1, 23),
        "Monthly",
    ),
    HkSeries(
        "CSD_CORE_CPI",
        "censtatd",
        "510-60002",
        "M",
        "UCC_CM_1920",
        "Year-on-year % change",
        "Underlying composite consumer price index, change over 12 months",
        "Percent",
        "core_consumer_prices",
        "inflation",
        "rate_percent",
        None,
        "lagging",
        "Underlying prices follow demand and costs with a lag.",
        "diff",
        _CPI,
        (1, 23),
        "Monthly",
    ),
    HkSeries(
        "CSD_UNEMPLOYMENT_RATE",
        "censtatd",
        "210-06101",
        "M3M",
        "SAUR",
        "(%)",
        "Unemployment rate, seasonally adjusted, 3-month moving average",
        "Percent",
        "unemployment_rate",
        "labour",
        "rate_percent",
        None,
        "lagging",
        "Firms add or cut jobs after demand has turned.",
        "diff",
        _LFS,
        (1, 19),
        "Monthly",
        "Seasonally Adjusted",
        {"SEX": ""},
    ),
    HkSeries(
        "CSD_EMPLOYMENT",
        "censtatd",
        "210-06101",
        "M3M",
        "EM",
        "No. ('000)",
        "Employed persons, 3-month moving average",
        "Thousands of persons",
        "employment",
        "labour",
        "count",
        None,
        "coincident",
        "Employment moves with output as the cycle runs.",
        "pct",
        _LFS,
        (1, 19),
        "Monthly",
        "Not Seasonally Adjusted",
        {"SEX": ""},
    ),
    HkSeries(
        "CSD_RETAIL_VOLUME",
        "censtatd",
        "620-67001",
        "M",
        "VOL_IDX_RS",
        "Index",
        "Retail sales, volume index",
        "Index (C&SD base)",
        "retail_trade_volume",
        "growth",
        "index",
        None,
        "coincident",
        "Households spend as the cycle runs.",
        "pct",
        _RETAIL,
        (2, 5),
        "Monthly",
    ),
    HkSeries(
        "CSD_RETAIL_VALUE",
        "censtatd",
        "620-67001",
        "M",
        "VAL_RS",
        "HK$ million",
        "Retail sales, value",
        "Millions of Hong Kong dollars",
        "retail_food_services_sales",
        "growth",
        "amount_currency",
        "HKD",
        "coincident",
        "Households spend as the cycle runs.",
        "pct",
        _RETAIL,
        (2, 5),
        "Monthly",
    ),
    HkSeries(
        "CSD_BUSINESS_SITUATION",
        "censtatd",
        "330-41001",
        "Q",
        "HC_PERCENT",
        "(%)",
        "Expected change in business situation, all sectors, net balance",
        "Percentage balance of opinions",
        "business_confidence",
        "growth",
        "index",
        None,
        "leading",
        "Firms' expectations turn before their output does.",
        "diff",
        _TENDENCY,
        (0, 28),  # published in the quarter it is about: 23 Jan, 24 Apr, 17 Jul, 16 Oct 2026
        "Quarterly",
        extra={"IND": "", "CCBSDesc": "Net balance = Better - Worse"},
        older=_SITUATION_BEFORE_2012,
    ),
    HkSeries(
        "HKMA_HIBOR_3M",
        "hkma",
        "monthly-statistical-bulletin/er-ir/hk-interbank-ir-endperiod",
        "",
        "ir_3m",
        "",
        "Hong Kong interbank offered rate, 3-month, end of month",
        "Percent",
        "yield_3m",
        "markets",
        "rate_percent",
        None,
        "leading",
        "Short rates follow the US policy rate to which the currency is pegged and lead the cycle.",
        "diff",
        "HKMA interbank interest rates",
        (1, 2),
        "Monthly",
    ),
    HkSeries(
        "CSD_VACANCIES",
        "censtatd",
        "215-16001",
        "M",
        "VAC",
        "No.",
        "Job vacancies in establishments, excluding the civil service",
        "Persons",
        "job_openings",
        "labour",
        "count",
        None,
        "leading",
        "Firms advertise posts before they hire.",
        "pct",
        "C&SD employment and vacancies statistics",
        (6, 1),
        "Quarterly",
        extra={"IND": ""},
    ),
    HkSeries(
        "HKMA_EFN_2Y",
        "hkma",
        "monthly-statistical-bulletin/efbn/efbn-yield-endperiod",
        "",
        "efn_2y",
        "",
        "Exchange Fund Notes yield, 2 years, end of month",
        "Percent",
        "yield_2y",
        "markets",
        "rate_percent",
        None,
        "leading",
        "Two-year yields price where policy rates are expected to go.",
        "diff",
        "HKMA Exchange Fund Bills and Notes yields",
        (1, 2),
        "Monthly",
    ),
)
HK_BY_ID = {s.id: s for s in HK_SERIES}
