"""Series added to close coverage gaps (Sprints 1-4 of the v3 workbook), each checked at its source.

Checked live on 13 Nov 2026. What was added, and what was left out and why:

- FRED/ALFRED (old rule H, not re-measured under rule 38): real GDP for Germany, France, Italy,
  Japan and Canada, and the goods trade
  balance of five economies (the UK is left out: its series fell overdue on 13 Nov 2026, because
  FRED posts the OECD's UK figures every second month), all seasonally adjusted with vintages.
  Left out because FRED's copy is frozen: industrial production (`*PROINDMISMEI`, last March
  2024) and core CPI (`*CPICORMINMEI`,
  last March 2025 or June 2021), the OECD's MEI series that FRED no longer updates; the UK real GDP
  series `CLVMNACSCAB1GQUK` (marked DISCONTINUED, last July 2020); and the Brazilian and South
  African unemployment series (`LRHUTTTT{BR,ZA}M156S` do not exist on FRED).
- ONS (the original producer, rule 38; old rule H, UK fallback): unemployment rate, real GDP and
  core CPI, where FRED has no current
  seasonally adjusted series with vintages. The ONS publishes the latest values only, so each period
  is dated by its usual release lag, erring late (rule 9).
- Every series here starts in 1990 where the source goes back that far (Rule 33).
"""

from dataclasses import dataclass
from datetime import date
from typing import Literal

HISTORY_START = date(1990, 1, 1)  # Rule 33: the training horizon for every series added from now on


@dataclass(frozen=True)
class FredAddition:
    id: str
    country: str  # ISO2
    dimension: Literal["growth", "external", "labour", "inflation", "markets", "fiscal"]
    concept: str
    unit_kind: str
    currency: str | None
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]
    published_as_change: bool = False  # already a growth rate: never changed again


_GDP_REASON = "Output is the cycle itself: real GDP moves with it."
_TRADE_REASON = "Trade balances adjust after the cycle has turned."
_BALANCE_REASON = "Trade and income balances adjust after the cycle has turned."
_FLOW_REASON = "Exports and imports move with demand at home and abroad as the cycle does."

FRED_ADDITIONS: tuple[FredAddition, ...] = (
    *(
        FredAddition(
            sid,
            iso2,
            "growth",
            "real_gdp",
            "amount_currency",
            ccy,
            "coincident",
            _GDP_REASON,
            "pct",
        )
        for sid, iso2, ccy in (
            ("CLVMNACSCAB1GQDE", "DE", "EUR"),  # Millions of Chained 2010 Euros
            ("CLVMNACSCAB1GQFR", "FR", "EUR"),
            ("CLVMNACSCAB1GQIT", "IT", "EUR"),
            ("JPNRGDPEXP", "JP", "JPY"),  # Billions of Chained 2015 Yen
            ("NGDPRSAXDCCAQ", "CA", "CAD"),  # Millions of domestic currency, real
        )
    ),
    *(
        FredAddition(
            f"XTNTVA01{iso2}M667S",
            iso2,
            "external",
            "merchandise_trade_balance",
            "amount_currency",
            "USD",
            "lagging",
            _TRADE_REASON,
            "diff",
        )
        for iso2 in (
            "DE",
            "FR",
            "IT",
            "JP",
            "CA",
            "AU",
            "IN",
            "NZ",
        )  # US dollars, exchange rate converted
    ),
)
FRED_ADDITIONS = (
    *FRED_ADDITIONS,
    # South Africa: quarterly (the OECD has no monthly series), seasonally adjusted with vintages.
    FredAddition(
        "LRUNTTTTZAQ156S",
        "ZA",
        "labour",
        "unemployment_rate",
        "rate_percent",
        None,
        "lagging",
        "Employers hire and fire after output has already turned.",
        "diff",
    ),
)
# Portugal's consumer prices were FRED's copy of Eurostat's HICP (CP0000PTM086NEST) from 18 Nov
# 2026; from 19 Nov 2026 they come from Eurostat itself (HICP_GEO below, rule 38).
#
# 24 Dec 2026. New Zealand's rates and labour cost are the OECD's, which FRED republishes; its
# Reserve Bank's site was not read (nz_ids.py). Government credit is the BIS's, at nominal value,
# read from FRED because the BIS service answered 503 that day; FRED has no market-value series
# for either economy.
FRED_ADDITIONS = (
    *FRED_ADDITIONS,
    FredAddition(
        "IRLTLT01NZM156N", "NZ", "markets", "yield_10y", "rate_percent", None, "leading",
        "Bond yields price expected growth and policy before they show in the data.", "diff",
    ),
    *(
        FredAddition(
            f"IRLTLT01{iso2}M156N", iso2, "markets", "yield_10y", "rate_percent", None, "leading",
            "Bond yields price expected growth and policy before they show in the data.", "diff",
        )
        for iso2 in ("NO", "KR", "ZA")
    ),
    FredAddition(
        "IR3TIB01NZM156N", "NZ", "markets", "yield_3m", "rate_percent", None, "leading",
        "Short rates follow policy, which moves ahead of growth.", "diff",
    ),
    FredAddition(
        "ULQEUL01NZQ659S", "NZ", "labour", "unit_labour_costs", "rate_percent", None, "lagging",
        "Pay adjusts after output has turned.", "diff", published_as_change=True,
    ),
    *(
        FredAddition(
            f"Q{iso2}GAN770A", iso2, "fiscal", "government_credit_to_gdp", "ratio", None,
            "lagging", "Government debt rises in a downturn and falls slowly after.", "diff",
        )
        for iso2 in ("NZ", "IN")
    ),
)  # fmt: skip
FRED_ADDITION_BY_ID = {a.id: a for a in FRED_ADDITIONS}


@dataclass(frozen=True)
class OnsSeries:
    id: str  # QuFin id: ONS_<CDID>
    cdid: str
    path: str  # the time series page; /data on it returns JSON
    frequency: Literal["Monthly", "Quarterly"]
    title: str
    units: str
    concept: str
    dimension: Literal["growth", "inflation", "labour", "external", "fiscal"]
    unit_kind: str
    currency: str | None
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]
    published_as_change: bool = False
    seasonal_adjustment: str = "Seasonally Adjusted"  # stocks are published unadjusted


ONS_SERIES: tuple[OnsSeries, ...] = (
    OnsSeries(
        "ONS_MGSX",
        "MGSX",
        "employmentandlabourmarket/peoplenotinwork/unemployment/timeseries/mgsx/lms",
        "Monthly",
        "Unemployment rate (aged 16 and over, seasonally adjusted)",
        "Percent",
        "unemployment_rate",
        "labour",
        "rate_percent",
        None,
        "lagging",
        "Employers hire and fire after output has already turned.",
        "diff",
    ),
    OnsSeries(
        "ONS_ABMI",
        "ABMI",
        "economy/grossdomesticproductgdp/timeseries/abmi/qna",
        "Quarterly",
        "Gross domestic product: chained volume measures, seasonally adjusted",
        "Millions of Pounds, chained volume measures",
        "real_gdp",
        "growth",
        "amount_currency",
        "GBP",
        "coincident",
        _GDP_REASON,
        "pct",
    ),
    OnsSeries(
        "ONS_DKO8",
        "DKO8",
        "economy/inflationandpriceindices/timeseries/dko8/mm23",
        "Monthly",
        "CPI 12-month rate: excluding energy, food, alcoholic beverages and tobacco",
        "Percentage change",
        "core_consumer_prices",
        "inflation",
        "rate_percent",
        None,
        "lagging",
        "Prices follow activity with a lag.",
        "diff",
        published_as_change=True,
    ),
)
ONS_SERIES = (
    *ONS_SERIES,
    OnsSeries(
        "ONS_BOKI",
        "BOKI",
        "economy/nationalaccounts/balanceofpayments/timeseries/boki/mret",
        "Monthly",
        "Trade in goods: worldwide balance, balance of payments basis, current prices, SA",
        "Millions of Pounds",
        "merchandise_trade_balance",
        "external",
        "amount_currency",
        "GBP",
        "lagging",
        _TRADE_REASON,
        "diff",
    ),
)
ONS_SERIES = (
    *ONS_SERIES,
    # Added 15 Dec 2026: the ONS is the original producer and was current to October 2026 on
    # 15 Dec (history from 1948 and 1996); the OECD copy of production stopped at August 2026
    # (rule 38). Both are the ONS's monthly seasonally adjusted volume indices.
    OnsSeries(
        "ONS_K222",
        "K222",
        "economy/economicoutputandproductivity/output/timeseries/k222/diop",
        "Monthly",
        "Index of Production: production industries (B-E), chained volume, seasonally adjusted",
        "Index, base year = 100",
        "industrial_production",
        "growth",
        "index",
        None,
        "coincident",
        "Factory, mine and utility output is part of the cycle itself.",
        "pct",
    ),
    OnsSeries(
        "ONS_J5EK",
        "J5EK",
        "businessindustryandtrade/retailindustry/timeseries/j5ek/drsi",
        "Monthly",
        "Retail sales volume: all retailers including automotive fuel, seasonally adjusted",
        "Index, base year = 100",
        "retail_trade_volume",
        "growth",
        "index",
        None,
        "coincident",
        "Household spending moves with the cycle.",
        "pct",
    ),
)
ONS_SERIES = (
    *ONS_SERIES,
    # 16 Dec 2026: the ONS publishes the monthly total (goods and services) balance, current to
    # October 2026; the staged OECD copy was quarterly and a quarter behind (rule 38).
    OnsSeries(
        "ONS_IKBJ",
        "IKBJ",
        "economy/nationalaccounts/balanceofpayments/timeseries/ikbj/mret",
        "Monthly",
        "Total trade in goods and services: worldwide balance, balance of payments basis, "
        "current prices, SA",
        "Millions of Pounds",
        "trade_balance",
        "external",
        "amount_currency",
        "GBP",
        "lagging",
        _TRADE_REASON,
        "diff",
    ),
)
_IIP_REASON = "What a country owes abroad builds up slowly and follows the cycle."
_IIP_PATH = "economy/nationalaccounts/balanceofpayments/timeseries/{}/ukea"
ONS_SERIES = (
    *ONS_SERIES,
    # 16 Dec 2026: the UK's international investment position, quarterly from 1977 (liabilities
    # from 1972) to 2026 Q2, next release 22 Dec 2026 (read from the ONS pages). Assets less
    # liabilities equals the net position: 15,265,296 - 15,462,066 = -196,770 (2026 Q2).
    OnsSeries(
        "ONS_HBQC",
        "HBQC",
        _IIP_PATH.format("hbqc"),
        "Quarterly",
        "International investment position: net, not seasonally adjusted",
        "Millions of Pounds",
        "net_international_investment_position",
        "external",
        "amount_currency",
        "GBP",
        "lagging",
        _IIP_REASON,
        "diff",
        seasonal_adjustment="Not Seasonally Adjusted",
    ),
    OnsSeries(
        "ONS_HBQA",
        "HBQA",
        _IIP_PATH.format("hbqa"),
        "Quarterly",
        "International investment position: total assets, not seasonally adjusted",
        "Millions of Pounds",
        "external_assets",
        "external",
        "amount_currency",
        "GBP",
        "lagging",
        _IIP_REASON,
        "pct",
        seasonal_adjustment="Not Seasonally Adjusted",
    ),
    OnsSeries(
        "ONS_HBQB",
        "HBQB",
        _IIP_PATH.format("hbqb"),
        "Quarterly",
        "International investment position: total liabilities, not seasonally adjusted",
        "Millions of Pounds",
        "external_liabilities",
        "external",
        "amount_currency",
        "GBP",
        "lagging",
        _IIP_REASON,
        "pct",
        seasonal_adjustment="Not Seasonally Adjusted",
    ),
)
ONS_SERIES = (
    *ONS_SERIES,
    # 26 Dec 2026: employment from 1971 and factory-gate prices from 1957, read on the ONS pages.
    OnsSeries(
        "ONS_MGRZ",
        "MGRZ",
        "employmentandlabourmarket/peopleinwork/employmentandemployeetypes/timeseries/mgrz/lms",
        "Monthly",
        "Number of people in employment (aged 16 and over, seasonally adjusted)",
        "Thousands of Persons",
        "employment",
        "labour",
        "count",
        None,
        "lagging",
        "Employers hire and fire after output has already turned.",
        "pct",
    ),
    OnsSeries(
        "ONS_GB7S",
        "GB7S",
        "economy/inflationandpriceindices/timeseries/gb7s/ppi",
        "Monthly",
        "Producer price index, output, domestic: manufactured products, excluding duty",
        "Index, 2015=100",
        "industrial_producer_prices",
        "inflation",
        "index",
        None,
        "coincident",
        "Factory-gate prices move with demand and input costs.",
        "pct",
        seasonal_adjustment="Not Seasonally Adjusted",
    ),
    OnsSeries(
        "ONS_AP2Y",
        "AP2Y",
        "employmentandlabourmarket/peopleinwork/employmentandemployeetypes/timeseries/ap2y/unem",
        "Monthly",
        "Vacancies, United Kingdom, three-month average, seasonally adjusted",
        "Thousands",
        "job_openings",
        "labour",
        "count",
        None,
        "leading",
        "Firms advertise posts before they hire.",
        "pct",
    ),
    OnsSeries(
        "ONS_ABJR",
        "ABJR",
        "economy/nationalaccounts/satelliteaccounts/timeseries/abjr/ukea",
        "Quarterly",
        "Household final consumption expenditure, chained volumes, seasonally adjusted",
        "Millions of pounds, chained volumes",
        "real_consumer_spending",
        "growth",
        "amount_currency",
        "GBP",
        "coincident",
        "Households spend as the cycle runs.",
        "pct",
    ),
    OnsSeries(
        "ONS_LNNL",
        "LNNL",
        "employmentandlabourmarket/peopleinwork/labourproductivity/timeseries/lnnl/ucst",
        "Quarterly",
        "Unit labour costs, whole economy, seasonally adjusted",
        "Index, 2024=100",
        "unit_labour_costs",
        "inflation",
        "index",
        None,
        "lagging",
        "Labour costs per unit rise late in an upswing.",
        "pct",
    ),
    OnsSeries(
        "ONS_D7F5",
        "D7F5",
        "economy/inflationandpriceindices/timeseries/d7f5/mm23",
        "Monthly",
        "CPI, services",
        "Index, 2015=100",
        "services_prices",
        "inflation",
        "index",
        None,
        "lagging",
        "Services prices follow wages and demand with a lag.",
        "pct",
        seasonal_adjustment="Not Seasonally Adjusted",
    ),
)
ONS_BY_ID = {s.id: s for s in ONS_SERIES}
ONS_COUNTRY = "GB"

# Residential property prices (BIS, nominal index 2010 = 100, quarterly) for the economies the BIS
# covers that QuFin tracks. Russia is left out: the BIS stopped receiving official Russian data
# in 2022 for its other series (see bis_ids.py). Japan is left out too: its latest quarter was
# 2025 Q4 on 13 Nov 2026 while every other economy had 2026 Q2, so the release check failed it as
# overdue (rule 1); add it when the BIS catches up. Singapore is left out: the
# producer's own copy of the same index is stored (SINGSTAT_HOME_PRICES, rules 16 and 38,
# 24 Dec 2026). The euro area has no property price series.
SPP_AREAS: tuple[str, ...] = (
    "AU", "BR", "CA", "CH", "CN", "CZ", "DE", "DK", "FR", "GB", "HK", "HU", "ID", "IN", "IT",
    "KR", "MX", "NO", "NZ", "PL", "SE", "TR", "US", "ZA",
)  # fmt: skip

# Kuwait publishes a policy rate (the BIS carries it, current to October 2026); Qatar does not.
KUWAIT_POLICY = "KW"
# Germany, France and Italy: effective exchange rates and credit are published per country; their
# policy rate is the ECB's, already stored for the euro area (rule 16).
EURO_MEMBERS: tuple[str, ...] = ("DE", "FR", "IT")


@dataclass(frozen=True)
class EurostatSeries:
    id: str  # QuFin id: ESTAT_<MEASURE>_<geo>
    country: str  # ISO2 ("EA" for the euro area)
    dataset: str
    filters: dict[str, str]
    title: str
    units: str
    adjustment: str
    concept: str
    dimension: Literal[
        "growth", "inflation", "labour", "external", "housing", "sentiment", "policy", "fiscal"
    ]
    unit_kind: str
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]
    published_as_change: bool = False
    release: str = "Eurostat"
    frequency: Literal["Monthly", "Quarterly"] = "Monthly"
    currency: str | None = None  # for an amount in a currency


# Industrial production (seasonally and calendar adjusted, 2021 = 100) for the euro area and its
# three largest economies, and core HICP for the three (the euro area's is already stored from
# the ECB, rule 16). FRED's copies stopped in 2024 and 2025 (see above). Checked 13 Nov 2026:
# production to September 2026 and from 1990; core HICP (annual rate, COICOP 2018 dataset
# `prc_hicp_minr`) to October 2026 and from 1997. The old `prc_hicp_midx` ends in December 2025.
_IP = {"freq": "M", "indic_bt": "PRD", "nace_r2": "B-D", "s_adj": "SCA", "unit": "I21"}
_CORE = {"freq": "M", "unit": "RCH_A", "coicop18": "TOT_X_NRG_FOOD"}
EUROSTAT_SERIES: tuple[EurostatSeries, ...] = (
    *(
        EurostatSeries(
            f"ESTAT_IP_{geo}",
            iso2,
            "sts_inpr_m",
            {**_IP, "geo": geo},
            f"Production in industry, seasonally and calendar adjusted, {geo}",
            "Index, 2021=100",
            "Seasonally and Calendar Adjusted",
            "industrial_production",
            "growth",
            "index",
            "coincident",
            "Output is the cycle itself: production moves with it.",
            "pct",
            release="Eurostat Short-term business statistics",
        )
        for geo, iso2 in (("EA21", "EA"), ("DE", "DE"), ("FR", "FR"), ("IT", "IT"))
    ),
    *(
        EurostatSeries(
            f"ESTAT_CORE_{geo}",
            geo,
            "prc_hicp_minr",
            {**_CORE, "geo": geo},
            f"HICP excluding energy, food, alcohol and tobacco: annual rate of change, {geo}",
            "Percentage change",
            "Not Seasonally Adjusted",
            "core_consumer_prices",
            "inflation",
            "rate_percent",
            "lagging",
            "Prices follow activity with a lag.",
            "diff",
            published_as_change=True,
            release="Eurostat HICP",
        )
        for geo in ("DE", "FR", "IT")
    ),
)
# Monthly unemployment (seasonally adjusted, percent of the labour force, ages 15 to 74 and over as
# Eurostat defines it) for the EU members that had only the World Bank's annual figure and the
# Euro Area aggregate (rule 38 (b)):
# probed live on 13 Nov 2026, current to September or October 2026. Greece is "EL" at Eurostat.
# Bulgaria and Malta answered HTTP 307 on 13 Nov, during Eurostat's announced maintenance window;
# both answered 200 on 14 Nov, so they were loaded then.
_UNE = {"freq": "M", "s_adj": "SA", "age": "TOTAL", "unit": "PC_ACT", "sex": "T"}
_UNE_GEO: dict[str, str] = {
    "EA21": "EA",
    "AT": "AT",
    "BE": "BE",
    "BG": "BG",
    "HR": "HR",
    "CY": "CY",
    "EE": "EE",
    "FI": "FI",
    "EL": "GR",
    "IE": "IE",
    "LV": "LV",
    "LT": "LT",
    "LU": "LU",
    "MT": "MT",
    "NL": "NL",
    "PT": "PT",
    "RO": "RO",
    "SK": "SK",
    "SI": "SI",
    "ES": "ES",
}
EUROSTAT_SERIES = (
    *EUROSTAT_SERIES,
    *(
        EurostatSeries(
            f"ESTAT_UNE_{geo}",
            iso2,
            "une_rt_m",
            {**_UNE, "geo": geo},
            f"Unemployment rate, seasonally adjusted, total, {geo}",
            "Percent",
            "Seasonally Adjusted",
            "unemployment_rate",
            "labour",
            "rate_percent",
            "lagging",
            "Employers hire and fire after output has already turned.",
            "diff",
            release="Eurostat Labour market",
        )
        for geo, iso2 in _UNE_GEO.items()
    ),
)
# Rule 38, 19 Nov 2026: consumer prices from Eurostat's HICP, all items, annual rate of change
# (`prc_hicp_minr`), for every economy where Eurostat's latest month was ahead of the series then
# serving the pair (October 2026 against September or August; Kosovo had none). For Albania,
# Belgium, Switzerland, Estonia, Luxembourg and Slovenia the IMF series was level with it
# (October too); the tie goes to the more native source, Eurostat (rule 38, Part 0). Eurostat
# publishes the final HICP about 15 to 18 days after the month and flags early figures `e`;
# the licence covers EU, EFTA and candidate economies (Bosnia, Moldova and Ukraine are not
# served). Greece is "EL" at Eurostat. See docs/assumptions-register.md section 4r.
HICP_GEO: dict[str, str] = {
    "AL": "AL", "AT": "AT", "BE": "BE", "BG": "BG", "CH": "CH", "CY": "CY", "CZ": "CZ",
    "DE": "DE", "DK": "DK", "EE": "EE", "ES": "ES", "FI": "FI", "FR": "FR", "GR": "EL",
    "HR": "HR", "HU": "HU", "IE": "IE", "IS": "IS", "IT": "IT", "LT": "LT", "LU": "LU",
    "LV": "LV", "ME": "ME", "MK": "MK", "MT": "MT", "NL": "NL", "NO": "NO", "PL": "PL",
    "PT": "PT", "RO": "RO", "RS": "RS", "SE": "SE", "SI": "SI", "SK": "SK", "TR": "TR",
    "XK": "XK",
}  # fmt: skip
_HICP = {"freq": "M", "unit": "RCH_A", "coicop18": "TOTAL"}
EUROSTAT_SERIES = (
    *EUROSTAT_SERIES,
    *(
        EurostatSeries(
            f"ESTAT_HICP_{geo}",
            iso2,
            "prc_hicp_minr",
            {**_HICP, "geo": geo},
            f"HICP, all items: annual rate of change, {geo}",
            "Percentage change",
            "Not Seasonally Adjusted",
            "consumer_prices",
            "inflation",
            "rate_percent",
            "lagging",
            "Inflation follows the cycle; it confirms rather than predicts.",
            "diff",
            published_as_change=True,
            release="Eurostat HICP",
        )
        for iso2, geo in HICP_GEO.items()
    ),
)
# Batch B, 22 Nov 2026: industrial production and core HICP, the same measures as above, for the
# economies Eurostat serves (rule 38, Bloc aggregator first) that had none. Each was staged and
# loaded over its full history with no missing month and the latest month in line with the
# others (production 2026-09, core HICP 2026-10). Belgium's production ended a month earlier and
# stays staged. Greece is "EL" at Eurostat. See docs/assumptions-register.md, section 5e.
BATCH_B_CORE: dict[str, str] = {
    "AL": "AL",
    "AT": "AT",
    "BE": "BE",
    "BG": "BG",
    "CH": "CH",
    "CY": "CY",
    "CZ": "CZ",
    "DK": "DK",
    "EE": "EE",
    "ES": "ES",
    "FI": "FI",
    "EL": "GR",
    "HR": "HR",
    "HU": "HU",
    "IE": "IE",
    "IS": "IS",
    "LT": "LT",
    "LU": "LU",
    "LV": "LV",
    "ME": "ME",
    "MK": "MK",
    "MT": "MT",
    "NL": "NL",
    "NO": "NO",
    "PL": "PL",
    "PT": "PT",
    "RO": "RO",
    "RS": "RS",
    "SE": "SE",
    "SI": "SI",
    "SK": "SK",
    "TR": "TR",
    "XK": "XK",
}
BATCH_B_IP: dict[str, str] = {
    "AT": "AT",
    "BE": "BE",
    "BG": "BG",
    "CH": "CH",
    "CY": "CY",
    "CZ": "CZ",
    "DK": "DK",
    "EE": "EE",
    "ES": "ES",
    "FI": "FI",
    "EL": "GR",
    "HR": "HR",
    "HU": "HU",
    "IE": "IE",
    "LT": "LT",
    "LU": "LU",
    "LV": "LV",
    "ME": "ME",
    "MK": "MK",
    "MT": "MT",
    "NL": "NL",
    "NO": "NO",
    "PL": "PL",
    "PT": "PT",
    "RO": "RO",
    "RS": "RS",
    "SE": "SE",
    "SI": "SI",
    "SK": "SK",
    "TR": "TR",
}
EUROSTAT_SERIES = (
    *EUROSTAT_SERIES,
    *(
        EurostatSeries(
            f"ESTAT_IP_{geo}",
            iso2,
            "sts_inpr_m",
            {**_IP, "geo": geo},
            f"Production in industry, seasonally and calendar adjusted, {geo}",
            "Index, 2021=100",
            "Seasonally and Calendar Adjusted",
            "industrial_production",
            "growth",
            "index",
            "coincident",
            "Output is the cycle itself: production moves with it.",
            "pct",
            release="Eurostat Short-term business statistics",
        )
        for geo, iso2 in BATCH_B_IP.items()
    ),
    *(
        EurostatSeries(
            f"ESTAT_CORE_{geo}",
            iso2,
            "prc_hicp_minr",
            {**_CORE, "geo": geo},
            f"HICP excluding energy, food, alcohol and tobacco: annual rate of change, {geo}",
            "Percentage change",
            "Not Seasonally Adjusted",
            "core_consumer_prices",
            "inflation",
            "rate_percent",
            "lagging",
            "Prices follow activity with a lag.",
            "diff",
            published_as_change=True,
            release="Eurostat HICP",
        )
        for geo, iso2 in BATCH_B_CORE.items()
    ),
)
# Batch C, 22 Nov 2026: real GDP (chain linked volumes 2020, national currency, seasonally and
# calendar adjusted, `namq_10_gdp`) and the current account (percent of GDP, `ei_bpm6ca_q`) for
# the economies Eurostat serves that had none (rule 38, Bloc aggregator first). Both are
# quarterly, each quarter dated at its first month. Each was staged and loaded over its full
# history with no missing quarter. See docs/assumptions-register.md, section 5g.
_GDP = {"freq": "Q", "unit": "CLV20_MNAC", "s_adj": "SCA", "na_item": "B1GQ"}
_CA = {
    "freq": "Q",
    "unit": "PC_GDP",
    "s_adj": "NSA",
    "sector10": "S1",
    "sectpart": "S1",
    "partner": "WRL_REST",
    "stk_flow": "BAL",
    "bop_item": "CA",
}
BATCH_C_GDP: dict[str, str] = {  # Eurostat geo -> currency
    "CH": "CHF", "NO": "NOK", "SE": "SEK", "DK": "DKK", "CZ": "CZK", "HU": "HUF", "PL": "PLN",
    "TR": "TRY",
}  # fmt: skip
# Turkey is left out: its latest quarter was 2026 Q1 when the others had Q2, and the release check
# marked it overdue (it stays a staged candidate until Eurostat catches up, rule 3).
BATCH_C_CA: tuple[str, ...] = (
    "DE", "FR", "IT", "CH", "NO", "SE", "DK", "CZ", "HU", "PL",
)  # fmt: skip
# Batch E, 25 Nov 2026: the 24 staged EU-country goods balances. Eurostat uses `EL` for Greece.
BATCH_E_TRADE: dict[str, str] = {
    "AT": "AT", "BE": "BE", "BG": "BG", "HR": "HR", "CY": "CY", "CZ": "CZ", "DK": "DK",
    "EE": "EE", "EL": "GR", "ES": "ES", "FI": "FI", "HU": "HU", "IE": "IE",
    "LT": "LT", "LU": "LU", "LV": "LV", "MT": "MT", "NL": "NL", "PL": "PL", "PT": "PT",
    "RO": "RO", "SE": "SE", "SI": "SI", "SK": "SK",
}  # fmt: skip
# Batch F, 26 Nov 2026: 20 residential house-price indices, including the EA21 aggregate.
BATCH_F_HPI: dict[str, str] = {
    "AT": "AT", "BE": "BE", "BG": "BG", "CY": "CY", "EE": "EE", "ES": "ES", "FI": "FI",
    "HR": "HR", "IE": "IE", "IS": "IS", "LT": "LT", "LU": "LU", "LV": "LV", "MT": "MT",
    "NL": "NL", "PT": "PT", "RO": "RO", "SI": "SI", "SK": "SK", "EA21": "EA",
}  # fmt: skip
EUROSTAT_SERIES = (
    *EUROSTAT_SERIES,
    *(
        EurostatSeries(
            f"ESTAT_GDP_{geo}",
            geo,
            "namq_10_gdp",
            {**_GDP, "geo": geo},
            f"Real GDP, chain linked volumes (2020), seasonally and calendar adjusted, {geo}",
            "National currency, chain linked volumes (2020)",
            "Seasonally and Calendar Adjusted",
            "real_gdp",
            "growth",
            "amount_currency",
            "coincident",
            "Output is the cycle itself: real GDP moves with it.",
            "pct",
            release="Eurostat National accounts",
            frequency="Quarterly",
            currency=currency,
        )
        for geo, currency in BATCH_C_GDP.items()
    ),
    *(
        EurostatSeries(
            f"ESTAT_CA_{geo}",
            geo,
            "ei_bpm6ca_q",
            {**_CA, "geo": geo},
            f"Current account balance with the rest of the world, percent of GDP, {geo}",
            "Percent of GDP",
            "Not Seasonally Adjusted",
            "current_account_to_gdp",
            "external",
            "ratio",
            "lagging",
            "The external balance adjusts after the cycle has turned.",
            "diff",
            release="Eurostat Balance of payments",
            frequency="Quarterly",
        )
        for geo in BATCH_C_CA
    ),
    *(
        EurostatSeries(
            f"ESTAT_TRADE_{geo}",
            country,
            "ei_eteu27_2020_m",
            {
                "freq": "M",
                "stk_flow": "BAL_RT",
                "unit": "MIO-EUR-SA",
                "partner": "WORLD",
                "indic": "ET-T",
                "geo": geo,
            },
            f"Goods trade balance with the world, {geo}",
            "Million euro",
            "Seasonally and Working Day Adjusted",
            "merchandise_trade_balance",
            "external",
            "amount_currency",
            "lagging",
            "Trade balances adjust after the cycle has turned.",
            "diff",
            release="Eurostat International trade in goods",
            frequency="Monthly",
            currency="EUR",
        )
        for geo, country in BATCH_E_TRADE.items()
    ),
    *(
        EurostatSeries(
            f"ESTAT_HPI_{geo}",
            country,
            "prc_hpi_q",
            {"freq": "Q", "purchase": "TOTAL", "unit": "I15_Q", "geo": geo},
            f"House price index, total purchases, 2015=100, {geo}",
            "Index, 2015=100",
            "Not Seasonally Adjusted",
            "residential_property_prices",
            "housing",
            "index",
            "leading",
            "House prices are sensitive to interest rates and lead the spending cycle.",
            "pct",
            release="Eurostat Residential House Price Index",
            frequency="Quarterly",
        )
        for geo, country in BATCH_F_HPI.items()
    ),
)
# Euro Area GDP is separate from batch C: it replaces the OECD series already serving the pair.
EUROSTAT_SERIES = (
    *EUROSTAT_SERIES,
    EurostatSeries(
        "ESTAT_GDP_EA21",
        "EA",
        "namq_10_gdp",
        {**_GDP, "geo": "EA21"},
        "Real GDP, chain linked volumes (2020), seasonally and calendar adjusted, EA21",
        "National currency, chain linked volumes (2020)",
        "Seasonally and Calendar Adjusted",
        "real_gdp",
        "growth",
        "amount_currency",
        "coincident",
        "Output is the cycle itself: real GDP moves with it.",
        "pct",
        release="Eurostat National accounts",
        frequency="Quarterly",
        currency="EUR",
    ),
)
EUROSTAT_BY_ID = {s.id: s for s in EUROSTAT_SERIES}


# Euro-area analogues of the US scorecard's indicators, served from 2 Dec 2026 (batch H): the
# euro area as a whole (`EA21`). Each was staged and loaded over its full history first
# (probe of 30 Nov 2026; docs/assumptions-register.md, section 5p). The ECB's yields and CISS
# wait for the owner's reading of the ECB's terms (rule 7) and stay staged. The surveys are the
# European Commission's, distributed through Eurostat (CC BY 4.0, legal notice read 2 Dec 2026).
_EA_BALANCE = "Index, balance of opinions (percentage points)"
EUROSTAT_SERIES = (
    *EUROSTAT_SERIES,
    EurostatSeries(
        "ESTAT_EA_EMP",
        "EA",
        "namq_10_pe",
        {"freq": "Q", "unit": "THS_PER", "s_adj": "SCA", "na_item": "EMP_DC", "geo": "EA21"},
        "Total employment, domestic concept, seasonally and calendar adjusted, euro area",
        "Thousand persons",
        "Seasonally and Calendar Adjusted",
        "employment",
        "labour",
        "count",
        "coincident",
        "Employment follows output with a short lag.",
        "pct",
        release="Eurostat National accounts: employment",
        frequency="Quarterly",
    ),
    EurostatSeries(
        "ESTAT_EA_RETAIL",
        "EA",
        "sts_trtu_m",
        {
            "freq": "M", "indic_bt": "VOL_SLS", "nace_r2": "G47", "s_adj": "SCA", "unit": "I21",
            "geo": "EA21",
        },
        "Retail trade, volume of sales, seasonally and calendar adjusted, euro area",
        "Index, 2021=100",
        "Seasonally and Calendar Adjusted",
        "retail_trade_volume",
        "growth",
        "index",
        "coincident",
        "Households spend as the cycle runs, so retail volumes move with it.",
        "pct",
        release="Eurostat Short-term business statistics: retail trade",
    ),
    EurostatSeries(
        "ESTAT_EA_HHCONS",
        "EA",
        "namq_10_gdp",
        {"freq": "Q", "unit": "CLV20_MEUR", "s_adj": "SCA", "na_item": "P31_S14", "geo": "EA21"},
        "Household final consumption, chain linked volumes (2020), euro area",
        "Million euro, chain linked volumes (2020)",
        "Seasonally and Calendar Adjusted",
        "real_consumer_spending",
        "growth",
        "amount_currency",
        "coincident",
        "Consumption is a large part of output and moves with it.",
        "pct",
        release="Eurostat National accounts",
        frequency="Quarterly",
        currency="EUR",
    ),
    EurostatSeries(
        "ESTAT_EA_PPI",
        "EA",
        "sts_inpp_m",
        {
            "freq": "M", "indic_bt": "PRC_PRR", "nace_r2": "B-E36", "s_adj": "NSA", "unit": "I21",
            "geo": "EA21",
        },
        "Producer prices in industry, total (home and export sales), euro area",
        "Index, 2021=100",
        "Not Seasonally Adjusted",
        "total_producer_prices",
        "inflation",
        "index",
        "coincident",
        "Factory prices follow input costs and demand as the cycle runs.",
        "pct",
        release="Eurostat Short-term business statistics: producer prices",
    ),
    EurostatSeries(
        "ESTAT_EA_SERV",
        "EA",
        "prc_hicp_minr",
        {"freq": "M", "unit": "RCH_A", "coicop18": "SERV", "geo": "EA21"},
        "HICP services: annual rate of change, euro area",
        "Percentage change",
        "Not Seasonally Adjusted",
        "services_prices",
        "inflation",
        "rate_percent",
        "lagging",
        "Services prices follow wages and demand with a lag.",
        "diff",
        published_as_change=True,
        release="Eurostat HICP",
    ),
    EurostatSeries(
        "ESTAT_EA_CCI",
        "EA",
        "ei_bssi_m_r2",
        {"freq": "M", "indic": "BS-CSMCI-BAL", "s_adj": "SA", "geo": "EA21"},
        "Consumer confidence indicator, balance, seasonally adjusted, euro area",
        _EA_BALANCE,
        "Seasonally Adjusted",
        "consumer_sentiment",
        "sentiment",
        "index",
        "leading",
        "Households change their plans before they change their spending.",
        "diff",
        release="European Commission Business and consumer surveys",
    ),
    EurostatSeries(
        "ESTAT_EA_ICI",
        "EA",
        "ei_bssi_m_r2",
        {"freq": "M", "indic": "BS-ICI-BAL", "s_adj": "SA", "geo": "EA21"},
        "Industrial confidence indicator, balance, seasonally adjusted, euro area",
        _EA_BALANCE,
        "Seasonally Adjusted",
        "business_confidence",
        "growth",
        "index",
        "leading",
        "Managers act on orders and expectations before output shows it.",
        "diff",
        release="European Commission Business and consumer surveys",
    ),
)  # fmt: skip
EUROSTAT_BY_ID = {s.id: s for s in EUROSTAT_SERIES}


# Euro-area gaps filled on 29 Dec 2026 at the owner's request (rule 45 intake records).
EUROSTAT_SERIES = (
    *EUROSTAT_SERIES,
    EurostatSeries(
        "ESTAT_EA_LCI",
        "EA",
        "lc_lci_r2_q",
        {
            "freq": "Q",
            "unit": "I20",
            "s_adj": "SCA",
            "nace_r2": "B-N",
            "lcstruct": "D1_D4_MD5",
            "geo": "EA21",
        },
        "Labour cost index per hour worked, industry, construction and market services, euro area",
        "Index, 2020=100",
        "Seasonally and Calendar Adjusted",
        "employment_cost_index",
        "labour",
        "index",
        "lagging",
        "Labour costs are set after activity and hiring have moved.",
        "pct",
        release="Eurostat Labour cost index",
        frequency="Quarterly",
    ),
    EurostatSeries(
        "ESTAT_EA_VACANCY_RATE",
        "EA",
        "jvs_q_r21",
        {
            "freq": "Q",
            "s_adj": "SA",
            "sizeclas": "TOTAL",
            "nace_r2_1": "B-T",
            "indic_em": "JVR",
            "geo": "EA21",
        },
        "Job vacancy rate, industry, construction and services, euro area",
        "Percent",
        "Seasonally Adjusted",
        "job_openings",
        "labour",
        "rate_percent",
        "leading",
        "Employers post fewer vacancies before they cut jobs.",
        "diff",
        release="Eurostat Job vacancy statistics",
        frequency="Quarterly",
    ),
    EurostatSeries(
        "ESTAT_EA_BUILDING_PERMITS",
        "EA",
        "sts_cobp_m",
        {
            "freq": "M",
            "indic_bt": "BPRM_DW",
            "cpa2_1": "CPA_F41001_X_410014",
            "s_adj": "SCA",
            "unit": "I21",
            "geo": "EA21",
        },
        "Building permits, number of dwellings, residential buildings, euro area",
        "Index, 2021=100",
        "Seasonally and Calendar Adjusted",
        "building_permits",
        "housing",
        "index",
        "leading",
        "Permits are issued before building work starts.",
        "pct",
        release="Eurostat Short-term business statistics: building permits",
        frequency="Monthly",
    ),
    EurostatSeries(
        "ESTAT_EA_ULC",
        "EA",
        "namq_10_lp_ulc",
        {
            "freq": "Q",
            "na_item": "NULC_HW",
            "s_adj": "SCA",
            "unit": "I20",
            "geo": "EA21",
        },
        "Nominal unit labour cost based on hours worked, euro area",
        "Index, 2020=100",
        "Seasonally and Calendar Adjusted",
        "unit_labour_costs",
        "inflation",
        "index",
        "lagging",
        "Unit labour costs follow wages and output late in the cycle.",
        "pct",
        release="Eurostat National accounts: productivity",
        frequency="Quarterly",
    ),
    EurostatSeries(
        "ESTAT_EA_WHOLESALE",
        "EA",
        "sts_trtu_m",
        {
            "freq": "M",
            "indic_bt": "NETTUR",
            "nace_r2": "G46",
            "s_adj": "SCA",
            "unit": "I21",
            "geo": "EA21",
        },
        "Wholesale trade turnover, value, euro area",
        "Index, 2021=100",
        "Seasonally and Calendar Adjusted",
        "wholesale_sales",
        "growth",
        "index",
        "coincident",
        "Wholesale sales move with orders and output.",
        "pct",
        release="Eurostat Short-term business statistics: retail trade",
        frequency="Monthly",
    ),
    EurostatSeries(
        "ESTAT_EA_RETAIL_VALUE",
        "EA",
        "sts_trtu_m",
        {
            "freq": "M",
            "indic_bt": "NETTUR",
            "nace_r2": "G47",
            "s_adj": "SCA",
            "unit": "I21",
            "geo": "EA21",
        },
        "Retail trade turnover, value, euro area",
        "Index, 2021=100",
        "Seasonally and Calendar Adjusted",
        "retail_food_services_sales",
        "growth",
        "index",
        "coincident",
        "Households spend as the cycle runs.",
        "pct",
        release="Eurostat Short-term business statistics: retail trade",
        frequency="Monthly",
    ),
)
EUROSTAT_BY_ID = {s.id: s for s in EUROSTAT_SERIES}


# Euro-area stand-ins, the owner's decision of 29 Dec 2026: each sits beside a gap it does not fill.
EUROSTAT_SERIES = (
    *EUROSTAT_SERIES,
    EurostatSeries(
        "ESTAT_EA_ESI",
        "EA",
        "ei_bssi_m_r2",
        {
            "freq": "M",
            "indic": "BS-ESI-I",
            "s_adj": "SA",
            "geo": "EA21",
        },
        "Economic Sentiment Indicator, seasonally adjusted, euro area",
        "Index, long-term average = 100",
        "Seasonally Adjusted",
        "ea_economic_sentiment",
        "sentiment",
        "index",
        "leading",
        "Firms and households change plans before activity does.",
        "diff",
        release="European Commission Business and consumer surveys",
        frequency="Monthly",
    ),
    EurostatSeries(
        "ESTAT_EA_HH_INCOME",
        "EA",
        "nasq_10_nf_tr",
        {
            "freq": "Q",
            "na_item": "B6G",
            "sector": "S14_S15",
            "unit": "CP_MEUR",
            "s_adj": "SCA",
            "direct": "PAID",
            "geo": "EA21",
        },
        "Gross disposable income of households, current prices, euro area",
        "Millions of Euro",
        "Seasonally and Calendar Adjusted",
        "ea_household_disposable_income",
        "growth",
        "amount_currency",
        "coincident",
        "Household income moves with output and jobs.",
        "pct",
        release="Eurostat Quarterly sector accounts",
        frequency="Quarterly",
        currency="EUR",
    ),
    EurostatSeries(
        "ESTAT_EA_OPERATING_SURPLUS",
        "EA",
        "nasq_10_nf_tr",
        {
            "freq": "Q",
            "na_item": "B2A3G",
            "sector": "S11",
            "unit": "CP_MEUR",
            "s_adj": "SCA",
            "direct": "PAID",
            "geo": "EA21",
        },
        "Gross operating surplus of non-financial corporations, current prices, euro area",
        "Millions of Euro",
        "Seasonally and Calendar Adjusted",
        "ea_operating_surplus",
        "growth",
        "amount_currency",
        "coincident",
        "Company earnings move with output.",
        "pct",
        release="Eurostat Quarterly sector accounts",
        frequency="Quarterly",
        currency="EUR",
    ),
    EurostatSeries(
        "ESTAT_EA_LTU_RATE",
        "EA",
        "une_ltu_q",
        {
            "freq": "Q",
            "indic_em": "LTU",
            "s_adj": "SA",
            "age": "Y15-74",
            "sex": "T",
            "unit": "PC_ACT",
            "geo": "EA21",
        },
        "Long-term unemployment rate (a year or more), ages 15 to 74, euro area",
        "Percent",
        "Seasonally Adjusted",
        "ea_long_term_unemployment",
        "labour",
        "rate_percent",
        "lagging",
        "Long spells build up well after a downturn starts.",
        "diff",
        release="Eurostat Labour Force Survey",
        frequency="Quarterly",
    ),
)
EUROSTAT_BY_ID = {s.id: s for s in EUROSTAT_SERIES}


# Leading indicators of Norway, Sweden and Denmark, 29 Dec 2026.
EUROSTAT_SERIES = (
    *EUROSTAT_SERIES,
    EurostatSeries(
        "ESTAT_PERMITS_NO",
        "NO",
        "sts_cobp_m",
        {
            "freq": "M",
            "indic_bt": "BPRM_DW",
            "cpa2_1": "CPA_F41001_X_410014",
            "s_adj": "SCA",
            "unit": "I21",
            "geo": "NO",
        },
        "Building permits, number of dwellings, residential buildings, Norway",
        "Index, 2021=100",
        "Seasonally and Calendar Adjusted",
        "building_permits",
        "housing",
        "index",
        "leading",
        "Permits are issued before building work starts.",
        "pct",
        release="Eurostat Short-term business statistics: building permits",
        frequency="Monthly",
    ),
    EurostatSeries(
        "ESTAT_VACANCY_NO",
        "NO",
        "jvs_q_r21",
        {
            "freq": "Q",
            "s_adj": "SA",
            "sizeclas": "TOTAL",
            "nace_r2_1": "B-T",
            "indic_em": "JVR",
            "geo": "NO",
        },
        "Job vacancy rate, Norway",
        "Percent",
        "Seasonally Adjusted",
        "job_openings",
        "labour",
        "rate_percent",
        "leading",
        "Firms advertise posts before they hire.",
        "diff",
        release="Eurostat Job vacancy statistics",
        frequency="Quarterly",
    ),
    EurostatSeries(
        "ESTAT_PERMITS_SE",
        "SE",
        "sts_cobp_m",
        {
            "freq": "M",
            "indic_bt": "BPRM_DW",
            "cpa2_1": "CPA_F41001_X_410014",
            "s_adj": "SCA",
            "unit": "I21",
            "geo": "SE",
        },
        "Building permits, number of dwellings, residential buildings, Sweden",
        "Index, 2021=100",
        "Seasonally and Calendar Adjusted",
        "building_permits",
        "housing",
        "index",
        "leading",
        "Permits are issued before building work starts.",
        "pct",
        release="Eurostat Short-term business statistics: building permits",
        frequency="Monthly",
    ),
    EurostatSeries(
        "ESTAT_VACANCY_SE",
        "SE",
        "jvs_q_r21",
        {
            "freq": "Q",
            "s_adj": "SA",
            "sizeclas": "TOTAL",
            "nace_r2_1": "B-T",
            "indic_em": "JVR",
            "geo": "SE",
        },
        "Job vacancy rate, Sweden",
        "Percent",
        "Seasonally Adjusted",
        "job_openings",
        "labour",
        "rate_percent",
        "leading",
        "Firms advertise posts before they hire.",
        "diff",
        release="Eurostat Job vacancy statistics",
        frequency="Quarterly",
    ),
    EurostatSeries(
        "ESTAT_PERMITS_DK",
        "DK",
        "sts_cobp_q",
        {
            "freq": "Q",
            "indic_bt": "BPRM_DW",
            "cpa2_1": "CPA_F41001_X_410014",
            "s_adj": "SCA",
            "unit": "I21",
            "geo": "DK",
        },
        "Building permits, number of dwellings, residential buildings, Denmark",
        "Index, 2021=100",
        "Seasonally and Calendar Adjusted",
        "building_permits",
        "housing",
        "index",
        "leading",
        "Permits are issued before building work starts.",
        "pct",
        release="Eurostat Short-term business statistics: building permits",
        frequency="Quarterly",
    ),
    EurostatSeries(
        "ESTAT_VACANCY_DK",
        "DK",
        "jvs_q_r21",
        {
            "freq": "Q",
            "s_adj": "SA",
            "sizeclas": "TOTAL",
            "nace_r2_1": "B-O",
            "indic_em": "JVR",
            "geo": "DK",
        },
        "Job vacancy rate, Denmark",
        "Percent",
        "Seasonally Adjusted",
        "job_openings",
        "labour",
        "rate_percent",
        "leading",
        "Firms advertise posts before they hire.",
        "diff",
        release="Eurostat Job vacancy statistics",
        frequency="Quarterly",
    ),
)
EUROSTAT_BY_ID = {s.id: s for s in EUROSTAT_SERIES}


# Gaps of Switzerland, Norway, Sweden and Denmark, 29 Dec 2026.
EUROSTAT_SERIES = (
    *EUROSTAT_SERIES,
    EurostatSeries(
        "ESTAT_SERVICES_CH",
        "CH",
        "prc_hicp_minr",
        {"freq": "M", "unit": "I25", "coicop18": "SERV", "geo": "CH"},
        "HICP services, Switzerland",
        "Index, 2025=100",
        "Not Seasonally Adjusted",
        "services_prices",
        "inflation",
        "index",
        "lagging",
        "Services prices follow wages and demand with a lag.",
        "pct",
        release="Eurostat HICP",
    ),
    EurostatSeries(
        "ESTAT_SERVICES_NO",
        "NO",
        "prc_hicp_minr",
        {"freq": "M", "unit": "I25", "coicop18": "SERV", "geo": "NO"},
        "HICP services, Norway",
        "Index, 2025=100",
        "Not Seasonally Adjusted",
        "services_prices",
        "inflation",
        "index",
        "lagging",
        "Services prices follow wages and demand with a lag.",
        "pct",
        release="Eurostat HICP",
    ),
    EurostatSeries(
        "ESTAT_SERVICES_SE",
        "SE",
        "prc_hicp_minr",
        {"freq": "M", "unit": "I25", "coicop18": "SERV", "geo": "SE"},
        "HICP services, Sweden",
        "Index, 2025=100",
        "Not Seasonally Adjusted",
        "services_prices",
        "inflation",
        "index",
        "lagging",
        "Services prices follow wages and demand with a lag.",
        "pct",
        release="Eurostat HICP",
    ),
    EurostatSeries(
        "ESTAT_SERVICES_DK",
        "DK",
        "prc_hicp_minr",
        {"freq": "M", "unit": "I25", "coicop18": "SERV", "geo": "DK"},
        "HICP services, Denmark",
        "Index, 2025=100",
        "Not Seasonally Adjusted",
        "services_prices",
        "inflation",
        "index",
        "lagging",
        "Services prices follow wages and demand with a lag.",
        "pct",
        release="Eurostat HICP",
    ),
    EurostatSeries(
        "ESTAT_ULC_CH",
        "CH",
        "namq_10_lp_ulc",
        {"freq": "Q", "na_item": "NULC_PER", "s_adj": "SCA", "unit": "I10", "geo": "CH"},
        "Nominal unit labour cost per person employed, Switzerland",
        "Index, 2010=100",
        "Seasonally and Calendar Adjusted",
        "unit_labour_costs",
        "inflation",
        "index",
        "lagging",
        "Labour costs per unit rise late in an upswing.",
        "pct",
        release="Eurostat Labour productivity and unit labour costs",
        frequency="Quarterly",
    ),
    EurostatSeries(
        "ESTAT_ULC_NO",
        "NO",
        "namq_10_lp_ulc",
        {"freq": "Q", "na_item": "NULC_HW", "s_adj": "SCA", "unit": "I20", "geo": "NO"},
        "Nominal unit labour cost based on hours worked, Norway",
        "Index, 2020=100",
        "Seasonally and Calendar Adjusted",
        "unit_labour_costs",
        "inflation",
        "index",
        "lagging",
        "Labour costs per unit rise late in an upswing.",
        "pct",
        release="Eurostat Labour productivity and unit labour costs",
        frequency="Quarterly",
    ),
    EurostatSeries(
        "ESTAT_ULC_DK",
        "DK",
        "namq_10_lp_ulc",
        {"freq": "Q", "na_item": "NULC_HW", "s_adj": "SCA", "unit": "I20", "geo": "DK"},
        "Nominal unit labour cost based on hours worked, Denmark",
        "Index, 2020=100",
        "Seasonally and Calendar Adjusted",
        "unit_labour_costs",
        "inflation",
        "index",
        "lagging",
        "Labour costs per unit rise late in an upswing.",
        "pct",
        release="Eurostat Labour productivity and unit labour costs",
        frequency="Quarterly",
    ),
    EurostatSeries(
        "ESTAT_LCI_DK",
        "DK",
        "lc_lci_r2_q",
        {
            "freq": "Q",
            "unit": "I20",
            "s_adj": "SCA",
            "nace_r2": "B-N",
            "lcstruct": "D1_D4_MD5",
            "geo": "DK",
        },
        "Labour cost index per hour worked, industry, construction and market services, Denmark",
        "Index, 2020=100",
        "Seasonally and Calendar Adjusted",
        "employment_cost_index",
        "inflation",
        "index",
        "lagging",
        "Wages are renegotiated after the cycle has turned.",
        "pct",
        release="Eurostat Labour cost index",
        frequency="Quarterly",
    ),
    EurostatSeries(
        "ESTAT_RETAIL_VALUE_NO",
        "NO",
        "sts_trtu_m",
        {
            "freq": "M",
            "indic_bt": "NETTUR",
            "nace_r2": "G47",
            "s_adj": "SCA",
            "unit": "I21",
            "geo": "NO",
        },
        "Retail trade turnover, value, Norway",
        "Index, 2021=100",
        "Seasonally and Calendar Adjusted",
        "retail_food_services_sales",
        "growth",
        "index",
        "coincident",
        "Households spend as the cycle runs.",
        "pct",
        release="Eurostat Trade turnover",
    ),
    EurostatSeries(
        "ESTAT_WHOLESALE_SE",
        "SE",
        "sts_trtu_m",
        {
            "freq": "M",
            "indic_bt": "NETTUR",
            "nace_r2": "G46",
            "s_adj": "SCA",
            "unit": "I21",
            "geo": "SE",
        },
        "Wholesale trade turnover, value, Sweden",
        "Index, 2021=100",
        "Seasonally and Calendar Adjusted",
        "wholesale_sales",
        "growth",
        "index",
        "coincident",
        "Wholesalers sell as goods move through the economy.",
        "pct",
        release="Eurostat Trade turnover",
    ),
    EurostatSeries(
        "ESTAT_HHCONS_CH",
        "CH",
        "namq_10_gdp",
        {
            "freq": "Q",
            "unit": "CLV15_MNAC",
            "s_adj": "SCA",
            "na_item": "P31_S14_S15",
            "geo": "CH",
        },
        "Household and non-profit consumption, chain linked volumes (2015), Switzerland",
        "Million national currency, chain linked volumes (2015)",
        "Seasonally and Calendar Adjusted",
        "real_consumer_spending",
        "growth",
        "amount_currency",
        "coincident",
        "Households spend as the cycle runs.",
        "pct",
        release="Eurostat National accounts",
        frequency="Quarterly",
        currency="CHF",
    ),
    EurostatSeries(
        "ESTAT_IPPI_CH",
        "CH",
        "sts_inpp_m",
        {
            "freq": "M",
            "indic_bt": "PRC_PRR",
            "nace_r2": "B-E36",
            "s_adj": "NSA",
            "unit": "I21",
            "geo": "CH",
        },
        "Industrial producer prices, total output, Switzerland",
        "Index, 2021=100",
        "Not Seasonally Adjusted",
        "industrial_producer_prices",
        "inflation",
        "index",
        "leading",
        "Factory prices feed through to consumer prices.",
        "pct",
        release="Eurostat Industrial producer prices",
    ),
    EurostatSeries(
        "ESTAT_DEBTSEC_NO",
        "NO",
        "gov_10q_ggdebt",
        {"freq": "Q", "na_item": "F3", "sector": "S13", "unit": "MIO_NAC", "geo": "NO"},
        "General government debt securities, face value, Norway",
        "Million national currency",
        "Not Seasonally Adjusted",
        "government_debt_securities",
        "fiscal",
        "amount_currency",
        "lagging",
        "Government borrowing rises after a downturn.",
        "pct",
        release="Eurostat Quarterly government debt",
        frequency="Quarterly",
        currency="NOK",
    ),
    EurostatSeries(
        "ESTAT_DEBTSEC_SE",
        "SE",
        "gov_10q_ggdebt",
        {"freq": "Q", "na_item": "F3", "sector": "S13", "unit": "MIO_NAC", "geo": "SE"},
        "General government debt securities, face value, Sweden",
        "Million national currency",
        "Not Seasonally Adjusted",
        "government_debt_securities",
        "fiscal",
        "amount_currency",
        "lagging",
        "Government borrowing rises after a downturn.",
        "pct",
        release="Eurostat Quarterly government debt",
        frequency="Quarterly",
        currency="SEK",
    ),
)
EUROSTAT_BY_ID = {s.id: s for s in EUROSTAT_SERIES}


EARNINGS_RELEASE = "OECD Hourly earnings"


@dataclass(frozen=True)
class OecdFlowSeries:
    id: str  # QuFin id: OECD_<MEASURE>_<area>
    country: str  # ISO2
    flow: str
    key: str  # fully specified: the OECD's partial keys return broken histories
    title: str
    units: str
    adjustment: str
    concept: str
    dimension: Literal[
        "growth", "external", "policy", "markets", "labour", "inflation", "sentiment", "housing"
    ]
    unit_kind: str
    currency: str | None
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]
    release: str
    frequency: Literal["Monthly", "Quarterly"] = "Quarterly"
    published_as_change: bool = False  # already a growth rate: never changed again


# Batch C, 22 Nov 2026: the OECD's quarterly national accounts (real GDP, chained volumes,
# national currency, seasonally adjusted) and balance of payments (current account balance,
# percent of GDP) for economies that had none and that Eurostat does not serve. Each was staged
# and loaded over its full history first.
_QNA_FLOW = "OECD.SDD.NAD,DSD_NAMAIN1@DF_QNA_EXPENDITURE_NATIO_CURR,"
_BOP_FLOW = "OECD.SDD.TPS,DSD_BOP@DF_BOP,"
BATCH_C_OECD_GDP: dict[str, tuple[str, str]] = {  # area -> (ISO2, currency)
    "BRA": ("BR", "BRL"), "SAU": ("SA", "SAR"),
    "COL": ("CO", "COP"),
}  # fmt: skip
BATCH_C_OECD_CA: dict[str, str] = {
    "USA": "US", "EA": "EA", "GBR": "GB", "JPN": "JP", "CHN": "CN", "IND": "IN", "BRA": "BR",
    "ZAF": "ZA", "ARG": "AR", "IDN": "ID", "SAU": "SA", "CHL": "CL",
    # Added 12 Dec 2026: the probe found these three current to 2026 Q1 and held by no source.
    "CAN": "CA", "AUS": "AU", "COL": "CO",
}  # fmt: skip
_OECD_FLOW_READY: tuple[OecdFlowSeries, ...] = (
    *(
        OecdFlowSeries(
            f"OECD_GDP_{area}",
            iso2,
            _QNA_FLOW,
            ".".join(["Q", "Y", area, "S1", "S1", "B1GQ", "", "", "", "XDC", "L", "N", ""]),
            f"Real GDP, chained volumes, national currency, seasonally adjusted, {area}",
            "National currency, chained volumes",
            "Seasonally Adjusted",
            "real_gdp",
            "growth",
            "amount_currency",
            currency,
            "coincident",
            "Output is the cycle itself: real GDP moves with it.",
            "pct",
            "OECD Quarterly national accounts",
        )
        for area, (iso2, currency) in BATCH_C_OECD_GDP.items()
    ),
    *(
        OecdFlowSeries(
            f"OECD_CA_{area}",
            iso2,
            _BOP_FLOW,
            ".".join([area, "WXD", "CA", "B", "T", "Q", "PT_B1GQ", ""]),
            f"Current account balance, percent of GDP, {area}",
            "Percent of GDP",
            "Seasonally and calendar adjusted",  # the OECD's ADJUSTMENT code Y, read 5 Dec 2026
            "current_account_to_gdp",
            "external",
            "ratio",
            None,
            "lagging",
            "The external balance adjusts after the cycle has turned.",
            "diff",
            "OECD Balance of payments",
        )
        for area, iso2 in BATCH_C_OECD_CA.items()
    ),
    # Batch F, 16 Dec 2026: Japan's industrial production and retail trade volume from the OECD's
    # short-term statistics (`DF_INDSERV`), which republishes the Ministry of Economy, Trade and
    # Industry's indices (METI blocks automated downloads, so the producer cannot be read direct).
    # Both are seasonally adjusted indices, 2015=100, monthly from 1955 to 2026-10 and 2026-09 on
    # 16 Dec 2026. The dataset's metadata names no third-party owner (docs/assumptions-register.md).
    OecdFlowSeries(
        "OECD_IP_JPN",
        "JP",
        "OECD.SDD.STES,DSD_STES@DF_INDSERV,",
        "JPN.M.PRVM.IX.BTE.Y._Z._Z.N",
        "Production volume, industry excluding construction, seasonally adjusted, JPN",
        "Index, 2015=100",
        "Seasonally Adjusted",
        "industrial_production",
        "growth",
        "index",
        None,
        "coincident",
        "Output is the cycle itself: production moves with it.",
        "pct",
        "OECD Short-term statistics: production and sales",
        "Monthly",
    ),
    OecdFlowSeries(
        "OECD_RETAIL_JPN",
        "JP",
        "OECD.SDD.STES,DSD_STES@DF_INDSERV,",
        "JPN.M.TOVM.IX.G47.Y._Z._Z.N",
        "Retail trade, volume of turnover, seasonally adjusted, JPN",
        "Index, 2015=100",
        "Seasonally Adjusted",
        "retail_trade_volume",
        "growth",
        "index",
        None,
        "coincident",
        "Households spend as the cycle runs, so retail volumes move with it.",
        "pct",
        "OECD Short-term statistics: production and sales",
        "Monthly",
    ),
    # China, 17 Dec 2026: broad money and the 10-year government bond yield from the OECD's
    # short-term statistics (`DF_MONAGG`, `DF_FINMARK`), which republish the People's Bank of China
    # and ChinaBond data; the dataflows carry the same NonProductionDataflow flag as Japan's.
    OecdFlowSeries(
        "OECD_M3_CHN",
        "CN",
        "OECD.SDD.STES,DSD_STES@DF_MONAGG,",
        "CHN.M.MABM.XDC._Z.N._Z._Z.N",
        "Broad money (M2), national currency, end of period, CHN",
        "Millions of national currency units",
        "Not Seasonally Adjusted",
        "money_supply",
        "policy",
        "amount_currency",
        "CNY",
        "leading",
        "Money growth feeds spending and prices with a lag.",
        "pct",
        "OECD Short-term statistics: monetary aggregates",
        "Monthly",
    ),
    OecdFlowSeries(
        "OECD_IRLT_CHN",
        "CN",
        "OECD.SDD.STES,DSD_STES@DF_FINMARK,",
        "CHN.M.IRLT.PA._Z._Z._Z._Z.N",
        "Long-term interest rate, 10-year government bond yield, CHN",
        "Percent per annum",
        "Not Seasonally Adjusted",
        "yield_10y",
        "markets",
        "rate_percent",
        None,
        "leading",
        "Bond yields price expected growth and policy before they show in the data.",
        "diff",
        "OECD Short-term statistics: financial market indicators",
        "Monthly",
    ),
)
# Served from 22 Nov 2026 (batch D): the OECD's terms of 1 July 2024 allow any use of its data,
# commercial included, with credit, unless the dataset's metadata names third-party owners; the
# two datasets name none (docs/assumptions-register.md, section 5h).
# Balance of payments beyond Europe (batch E, 9 Dec 2026): the OECD's quarterly balance-of-payments
# flow, US dollars at exchange rates, not seasonally adjusted, for the 19 economies of the
# taxonomy that Eurostat's tables do not cover and the OECD publishes (Costa Rica is not in the
# taxonomy). Probed live: current to the second or third quarter of 2026. Colombia and Mexico
# publish no capital account.
_BOP_OECD_GEO: dict[str, str] = {
    "ARG": "AR", "AUS": "AU", "BRA": "BR", "CAN": "CA", "CHL": "CL", "CHN": "CN", "COL": "CO",
    "GBR": "GB", "IDN": "ID", "IND": "IN", "ISR": "IL", "JPN": "JP", "KOR": "KR", "MEX": "MX",
    "NZL": "NZ", "RUS": "RU", "SAU": "SA", "TUR": "TR", "ZAF": "ZA",
}  # fmt: skip
_BOP_OECD_NO_KA = {"COL", "MEX"}
# Turkey's income and capital-account series stop in 2026 Q1 (overdue on 9 Dec 2026): not served.
_BOP_OECD_STALE = {("IN1", "TUR"), ("IN2", "TUR"), ("KA", "TUR")}
# (id part, measure, accounting entry, title, concept, cycle, reason, change)
_BOP_OECD_ITEMS: tuple[tuple[str, str, str, str, str, str, str, str], ...] = (
    ("SBAL", "S", "B", "Balance on services", "services_balance", "lagging",
     _BALANCE_REASON, "diff"),
    ("IN1BAL", "IN1", "B", "Balance on primary income", "primary_income_balance", "lagging",
     _BALANCE_REASON, "diff"),
    ("IN2BAL", "IN2", "B", "Balance on secondary income", "secondary_income_balance",
     "lagging", _BALANCE_REASON, "diff"),
    ("KABAL", "KA", "B", "Balance on capital account", "capital_account_balance", "lagging",
     _BALANCE_REASON, "diff"),
    ("GCRE", "G", "C", "Exports of goods", "goods_exports", "coincident", _FLOW_REASON, "pct"),
    ("GDEB", "G", "D", "Imports of goods", "goods_imports", "coincident", _FLOW_REASON, "pct"),
    ("SCRE", "S", "C", "Exports of services", "services_exports", "coincident",
     _FLOW_REASON, "pct"),
    ("SDEB", "S", "D", "Imports of services", "services_imports", "coincident",
     _FLOW_REASON, "pct"),
)  # fmt: skip
_STES = "OECD.SDD.STES,DSD_STES@"
_NSA, _SA = "Not Seasonally Adjusted", "Seasonally Adjusted"
_YIELD_REASON = "Bond yields price expected growth and policy before they show in the data."
_RATE_REASON = "Short rates follow policy, which moves ahead of growth."
# India, 24 Dec 2026: the national sources cannot be read from here (app/data/in_ids.py), so the
# OECD serves these pairs. Every key was read in full on that day.
INDIA_FLOWS: tuple[OecdFlowSeries, ...] = (
    OecdFlowSeries(
        "OECD_GDP_IND", "IN", "OECD.SDD.NAD,DSD_NAMAIN1@DF_QNA,",
        "Q.Y.IND.S1.S1.B1GQ._Z._Z._Z.XDC.LR.LA.T0102",
        "Real GDP, chained volumes (2020), annual level, seasonally adjusted, IND",
        "Millions of national currency units, chained volumes, annual level", _SA, "real_gdp",
        "growth", "amount_currency", "INR", "coincident",
        "Output is the cycle itself: real GDP moves with it.", "pct",
        "OECD Quarterly national accounts",
    ),
    OecdFlowSeries(
        "OECD_HHCONS_IND", "IN", "OECD.SDD.NAD,DSD_NAMAIN1@DF_QNA,",
        "Q.Y.IND.S1M.S1.P3._Z._Z._T.XDC.LR.LA.T0102",
        "Household consumption, chained volumes (2020), annual level, seasonally adjusted, IND",
        "Millions of national currency units, chained volumes, annual level", _SA,
        "real_consumer_spending",
        "growth", "amount_currency", "INR", "coincident",
        "Households spend as the cycle runs.", "pct", "OECD Quarterly national accounts",
    ),
    OecdFlowSeries(
        "OECD_CURRENT_ACCOUNT_IND", "IN", _BOP_FLOW, "IND.WXD.CA.B.T.Q.USD_EXC.N",
        "Current account balance, US dollars at exchange rates, IND",
        "Millions of US dollars, exchange-rate converted", _NSA, "current_account", "external",
        "amount_currency", "USD", "lagging", _BALANCE_REASON, "diff",
        "OECD Balance of payments",
    ),
    OecdFlowSeries(
        "OECD_TRADE_BALANCE_IND", "IN", _BOP_FLOW, "IND.WXD.G_S.B.T.Q.USD_EXC.N",
        "Balance on goods and services, US dollars at exchange rates, IND",
        "Millions of US dollars, exchange-rate converted", _NSA, "trade_balance", "external",
        "amount_currency", "USD", "lagging", _BALANCE_REASON, "diff",
        "OECD Balance of payments",
    ),
    OecdFlowSeries(
        "OECD_IP_IND", "IN", f"{_STES}DF_INDSERV,", "IND.M.PRVM.IX.BTE.Y._Z._Z.N",
        "Production volume, industry excluding construction, seasonally adjusted, IND",
        "Index, 2015=100", _SA, "industrial_production", "growth", "index", None, "coincident",
        "Output is the cycle itself: production moves with it.", "pct",
        "OECD Short-term statistics: production and sales", "Monthly",
    ),
    OecdFlowSeries(
        "OECD_M3_IND", "IN", f"{_STES}DF_MONAGG,", "IND.M.MABM.XDC._Z.N._Z._Z.N",
        "Broad money (M3), national currency, end of period, IND",
        "Millions of national currency units", _NSA, "money_supply", "policy",
        "amount_currency", "INR", "leading", "Money growth feeds spending and prices with a lag.",
        "pct", "OECD Short-term statistics: monetary aggregates", "Monthly",
    ),
    OecdFlowSeries(
        "OECD_IRLT_IND", "IN", f"{_STES}DF_FINMARK,", "IND.M.IRLT.PA._Z._Z._Z._Z.N",
        "Long-term interest rate, 10-year government bond yield, IND", "Percent per annum", _NSA,
        "yield_10y", "markets", "rate_percent", None, "leading", _YIELD_REASON, "diff",
        "OECD Short-term statistics: financial market indicators", "Monthly",
    ),
    OecdFlowSeries(
        "OECD_IR3_IND", "IN", f"{_STES}DF_FINMARK,", "IND.M.IR3TIB.PA._Z._Z._Z._Z.N",
        "Short-term interest rate, 3-month, IND", "Percent per annum", _NSA, "yield_3m",
        "markets", "rate_percent", None, "leading", _RATE_REASON, "diff",
        "OECD Short-term statistics: financial market indicators", "Monthly",
    ),
    OecdFlowSeries(
        "OECD_LEADING_IND", "IN", f"{_STES}DF_CLI,", "IND.M.LI.IX._Z.AA.IX._Z.H",
        "Composite leading indicator (amplitude adjusted), IND", "Index, long-term average = 100",
        "Amplitude Adjusted (OECD)", "leading_index", "growth", "index", None, "leading",
        "Built from series that turn before output.", "diff",
        "OECD Composite leading indicators", "Monthly",
    ),
)  # fmt: skip
# China, 26 Dec 2026: the growth rate the statistics office publishes, not the OECD's amounts. The
# amounts begin in 2011 and change price basis in 2026 without the earlier years being restated:
# they give 9.5% growth for the first quarter of 2026 where 5.0% is published.
CHINA_FLOWS: tuple[OecdFlowSeries, ...] = (
    OecdFlowSeries(
        "OECD_GDP_YOY_CHN", "CN", "OECD.SDD.NAD,DSD_NAMAIN1@DF_QNA,",
        "Q.Y.CHN.S1.S1.B1GQ._Z._Z._Z.PC.L.GY.T0102",
        "Real GDP, growth on the same quarter of the previous year, CHN",
        "Percentage change", _SA, "real_gdp", "growth", "rate_percent", None, "coincident",
        "Output is the cycle itself: real GDP moves with it.", "diff",
        "OECD Quarterly national accounts", published_as_change=True,
    ),
)  # fmt: skip
_KEI = "OECD.SDD.STES,DSD_KEI@DF_KEI,"
_MONEY_REASON = "Money growth feeds spending and prices with a lag."
_JOBS_REASON = "Employers hire and fire after output has already turned."
_OUTPUT_REASON = "Output is the cycle itself: production moves with it."
_SURVEY_BALANCE = "Percentage balance of opinions"


def _money(
    area: str, iso2: str, currency: str, adjusted: bool = False, series_id: str = ""
) -> OecdFlowSeries:
    return OecdFlowSeries(
        series_id or f"OECD_M3_{area}", iso2, f"{_STES}DF_MONAGG,",
        f"{area}.M.MABM.XDC._Z.{'Y' if adjusted else 'N'}._Z._Z.N",
        f"Broad money ({'M2' if area == 'KOR' else 'M3'}), national currency, "
        f"end of period, {area}",
        "Millions of national currency units", _SA if adjusted else _NSA, "money_supply", "policy",
        "amount_currency", currency, "leading", _MONEY_REASON, "pct",
        "OECD Short-term statistics: monetary aggregates", "Monthly",
    )  # fmt: skip


def _industry(area: str, iso2: str, activity: str, what: str) -> OecdFlowSeries:
    return OecdFlowSeries(
        f"OECD_IP_{area}", iso2, f"{_STES}DF_INDSERV,", f"{area}.M.PRVM.IX.{activity}.Y._Z._Z.N",
        f"Production volume, {what}, seasonally adjusted, {area}", "Index, 2015=100", _SA,
        "industrial_production", "growth", "index", None, "coincident", _OUTPUT_REASON, "pct",
        "OECD Short-term statistics: production and sales", "Monthly",
    )  # fmt: skip


def _retail(area: str, iso2: str) -> OecdFlowSeries:
    return OecdFlowSeries(
        f"OECD_RETAIL_{area}", iso2, f"{_STES}DF_INDSERV,", f"{area}.M.TOVM.IX.G47.Y._Z._Z.N",
        f"Retail trade, volume of turnover, seasonally adjusted, {area}", "Index, 2015=100", _SA,
        "retail_trade_volume", "growth", "index", None, "coincident",
        "Households spend as the cycle runs, so retail volumes move with it.", "pct",
        "OECD Short-term statistics: production and sales", "Monthly",
    )  # fmt: skip


def _gdp(area: str, iso2: str, currency: str) -> OecdFlowSeries:
    return OecdFlowSeries(
        f"OECD_GDP_{area}", iso2, "OECD.SDD.NAD,DSD_NAMAIN1@DF_QNA,",
        f"Q.Y.{area}.S1.S1.B1GQ._Z._Z._Z.XDC.LR.LA.T0102",
        f"Real GDP, chained volumes, annual level, seasonally adjusted, {area}",
        "Millions of national currency units, chained volumes, annual level", _SA, "real_gdp",
        "growth", "amount_currency", currency, "coincident",
        "Output is the cycle itself: real GDP moves with it.", "pct",
        "OECD Quarterly national accounts",
    )  # fmt: skip


def _bop_balance(area: str, iso2: str, measure: str) -> OecdFlowSeries:
    part, title, concept = {
        "CA": ("CURRENT_ACCOUNT", "Current account balance", "current_account"),
        "G_S": ("TRADE_BALANCE", "Balance on goods and services", "trade_balance"),
        "G": ("GOODS_BALANCE", "Balance on goods", "merchandise_trade_balance"),
    }[measure]
    return OecdFlowSeries(
        f"OECD_{part}_{area}", iso2, _BOP_FLOW, f"{area}.WXD.{measure}.B.T.Q.USD_EXC.N",
        f"{title}, US dollars at exchange rates, {area}",
        "Millions of US dollars, exchange-rate converted", _NSA, concept, "external",
        "amount_currency", "USD", "lagging", _BALANCE_REASON, "diff", "OECD Balance of payments",
    )  # fmt: skip


def _jobs(area: str, iso2: str, freq: Literal["Monthly", "Quarterly"]) -> OecdFlowSeries:
    return OecdFlowSeries(
        f"OECD_EMPLOYMENT_{area}", iso2, _KEI, f"{area}.{freq[0]}.EMP.PS._T.Y._Z",
        f"Employment, persons, seasonally adjusted, {area}", "Thousands of Persons", _SA,
        "employment", "labour", "count", None, "lagging", _JOBS_REASON, "pct",
        "OECD Key short-term economic indicators", freq,
    )  # fmt: skip


def _survey(
    area: str, iso2: str, freq: Literal["Monthly", "Quarterly"], measure: str
) -> OecdFlowSeries:
    business = measure == "BCICP"
    return OecdFlowSeries(
        f"OECD_{measure[:3]}_BALANCE_{area}", iso2, _KEI,
        f"{area}.{freq[0]}.{measure}.PB.{'C' if business else '_Z'}.Y._Z",
        f"{'Manufacturing' if business else 'Consumer'} confidence, national indicator, "
        f"seasonally adjusted, {area}", _SURVEY_BALANCE, _SA,
        "business_confidence" if business else "consumer_sentiment", "sentiment", "index", None,
        "leading", "Opinions turn before output and spending do.", "diff",
        "OECD Key short-term economic indicators", freq,
    )  # fmt: skip


def _core(area: str, iso2: str, freq: Literal["Monthly", "Quarterly"]) -> OecdFlowSeries:
    return OecdFlowSeries(
        f"OECD_CORE_CPI_{area}", iso2, "OECD.SDD.TPS,DSD_PRICES@DF_PRICES_ALL,",
        f"{area}.{freq[0]}.N.CPI.PA._TXCP01_NRG.N.GY",
        f"Consumer prices excluding food and energy, change on a year earlier, {area}",
        "Percentage change", _NSA, "core_consumer_prices", "inflation", "rate_percent", None,
        "lagging", "Prices follow activity with a lag.", "diff", "OECD Consumer prices", freq,
        published_as_change=True,
    )  # fmt: skip


# The main currencies' missing series, 26 Dec 2026. The OECD holds each one current; the national
# offices behind them were not read yet (docs/intake-records.csv says why for each).
FX_FLOWS: tuple[OecdFlowSeries, ...] = (
    *(
        _money(*a)
        for a in (
            ("SWE", "SE", "SEK"), ("DNK", "DK", "DKK"), ("MEX", "MX", "MXN"),
            ("BRA", "BR", "BRL"), ("ZAF", "ZA", "ZAR"),
        )
    ),
    _money("KOR", "KR", "KRW", adjusted=True, series_id="OECD_M3_SA_KOR"),
    _industry("BRA", "BR", "BTE", "industry excluding construction"),
    _industry("KOR", "KR", "BTE", "industry excluding construction"),
    _industry("MEX", "MX", "BTE", "industry excluding construction"),
    _industry("ZAF", "ZA", "C", "manufacturing"),
    *(_retail(*a) for a in (("KOR", "KR"), ("MEX", "MX"), ("BRA", "BR"), ("ZAF", "ZA"))),
    *(_gdp(*a) for a in (("KOR", "KR", "KRW"), ("MEX", "MX", "MXN"), ("ZAF", "ZA", "ZAR"))),
    _bop_balance("KOR", "KR", "CA"),
    *(
        _bop_balance(area, iso2, "G_S")
        for area, iso2 in (
            ("KOR", "KR"), ("CHN", "CN"),
        )
    ),
    _jobs("JPN", "JP", "Monthly"),
    _jobs("KOR", "KR", "Monthly"),
    _jobs("MEX", "MX", "Quarterly"),
    _survey("CAN", "CA", "Quarterly", "BCICP"),
    _survey("NOR", "NO", "Quarterly", "BCICP"),
    _survey("IND", "IN", "Quarterly", "BCICP"),
    _survey("BRA", "BR", "Monthly", "CCICP"),
    _core("KOR", "KR", "Monthly"),
    _core("NZL", "NZ", "Quarterly"),
    OecdFlowSeries(
        "OECD_IP_AUS", "AU", _KEI, "AUS.Q.PRVM.IX.BTE.Y._Z",
        "Production volume, industry excluding construction, seasonally adjusted, AUS",
        "Index, 2015=100", _SA, "industrial_production", "growth", "index", None, "coincident",
        _OUTPUT_REASON, "pct", "OECD Key short-term economic indicators",
    ),
    OecdFlowSeries(
        "OECD_UNEMPLOYMENT_CHE", "CH", _KEI, "CHE.Q.UNEMP.PT_LF._T.Y._Z",
        "Unemployment rate, seasonally adjusted, CHE", "Percent", _SA, "unemployment_rate",
        "labour", "rate_percent", None, "lagging", _JOBS_REASON, "diff",
        "OECD Key short-term economic indicators",
    ),
)  # fmt: skip
# Six more economies, staged in Nov 2026 and served on 29 Dec 2026. Eurostat has no such series for
# them (Hungary's money is national, outside the euro). Checked value by value at the OECD first.
STAGED_FLOWS: tuple[OecdFlowSeries, ...] = (
    _money("HUN", "HU", "HUF", adjusted=True),
    _money("ISL", "IS", "ISK", adjusted=True),
    _money("COL", "CO", "COP", adjusted=True),
    _industry("CHL", "CL", "BTE", "industry excluding construction"),
    *(
        _bop_balance(area, iso2, "G")
        for area, iso2 in (
            ("ARG", "AR"), ("IDN", "ID"), ("SAU", "SA"), ("ISR", "IL"), ("CHL", "CL"),
            ("COL", "CO"),
        )
    ),
    *(
        _bop_balance(area, iso2, "G_S")
        for area, iso2 in (
            ("ARG", "AR"), ("IDN", "ID"), ("SAU", "SA"), ("CHL", "CL"), ("COL", "CO"),
        )
    ),
)  # fmt: skip
OECD_FLOW_SERIES: tuple[OecdFlowSeries, ...] = (
    *_OECD_FLOW_READY,
    *INDIA_FLOWS,
    *CHINA_FLOWS,
    *FX_FLOWS,
    *STAGED_FLOWS,
    *(
        OecdFlowSeries(
            f"OECD_BOP_{part}_{area}",
            iso2,
            _BOP_FLOW,
            ".".join([area, "WXD", measure, entry, "T", "Q", "USD_EXC", "N"]),
            f"{title}, US dollars at exchange rates, {area}",
            "Millions of US dollars, exchange-rate converted",
            "Not Seasonally Adjusted",
            concept,
            "external",
            "amount_currency",
            "USD",
            cycle,  # type: ignore[arg-type]
            reason,
            change,  # type: ignore[arg-type]
            "OECD Balance of payments",
        )
        for part, measure, entry, title, concept, cycle, reason, change in _BOP_OECD_ITEMS
        for area, iso2 in _BOP_OECD_GEO.items()
        if not (measure == "KA" and area in _BOP_OECD_NO_KA)
        if (measure, area) not in _BOP_OECD_STALE or entry != "B"
    ),
)
# Gaps of eight economies, 29 Dec 2026: each key was read alone, a joint reply is cut short.
OECD_FLOW_SERIES = (
    *OECD_FLOW_SERIES,
    OecdFlowSeries(
        "OECD_IR3_JPN",
        "JP",
        "OECD.SDD.STES,DSD_STES@DF_FINMARK,",
        "JPN.M.IR3TIB.PA._Z._Z._Z._Z.N",
        "Short-term interest rate, 3-month, JPN",
        "Percent per annum",
        "Not Seasonally Adjusted",
        "yield_3m",
        "markets",
        "rate_percent",
        None,
        "leading",
        "Short rates move with expected policy and lead the cycle.",
        "diff",
        "OECD Short-term statistics: financial market indicators",
        "Monthly",
    ),
    OecdFlowSeries(
        "OECD_IR3_NOR",
        "NO",
        "OECD.SDD.STES,DSD_STES@DF_FINMARK,",
        "NOR.M.IR3TIB.PA._Z._Z._Z._Z.N",
        "Short-term interest rate, 3-month, NOR",
        "Percent per annum",
        "Not Seasonally Adjusted",
        "yield_3m",
        "markets",
        "rate_percent",
        None,
        "leading",
        "Short rates move with expected policy and lead the cycle.",
        "diff",
        "OECD Short-term statistics: financial market indicators",
        "Monthly",
    ),
    OecdFlowSeries(
        "OECD_IR3_DNK",
        "DK",
        "OECD.SDD.STES,DSD_STES@DF_FINMARK,",
        "DNK.M.IR3TIB.PA._Z._Z._Z._Z.N",
        "Short-term interest rate, 3-month, DNK",
        "Percent per annum",
        "Not Seasonally Adjusted",
        "yield_3m",
        "markets",
        "rate_percent",
        None,
        "leading",
        "Short rates move with expected policy and lead the cycle.",
        "diff",
        "OECD Short-term statistics: financial market indicators",
        "Monthly",
    ),
    OecdFlowSeries(
        "OECD_IR3_KOR",
        "KR",
        "OECD.SDD.STES,DSD_STES@DF_FINMARK,",
        "KOR.M.IR3TIB.PA._Z._Z._Z._Z.N",
        "Short-term interest rate, 3-month, KOR",
        "Percent per annum",
        "Not Seasonally Adjusted",
        "yield_3m",
        "markets",
        "rate_percent",
        None,
        "leading",
        "Short rates move with expected policy and lead the cycle.",
        "diff",
        "OECD Short-term statistics: financial market indicators",
        "Monthly",
    ),
    OecdFlowSeries(
        "OECD_IR3_MEX",
        "MX",
        "OECD.SDD.STES,DSD_STES@DF_FINMARK,",
        "MEX.M.IR3TIB.PA._Z._Z._Z._Z.N",
        "Short-term interest rate, 3-month, MEX",
        "Percent per annum",
        "Not Seasonally Adjusted",
        "yield_3m",
        "markets",
        "rate_percent",
        None,
        "leading",
        "Short rates move with expected policy and lead the cycle.",
        "diff",
        "OECD Short-term statistics: financial market indicators",
        "Monthly",
    ),
    OecdFlowSeries(
        "OECD_IR3_ZAF",
        "ZA",
        "OECD.SDD.STES,DSD_STES@DF_FINMARK,",
        "ZAF.M.IR3TIB.PA._Z._Z._Z._Z.N",
        "Short-term interest rate, 3-month, ZAF",
        "Percent per annum",
        "Not Seasonally Adjusted",
        "yield_3m",
        "markets",
        "rate_percent",
        None,
        "leading",
        "Short rates move with expected policy and lead the cycle.",
        "diff",
        "OECD Short-term statistics: financial market indicators",
        "Monthly",
    ),
    OecdFlowSeries(
        "OECD_STARTS_JPN",
        "JP",
        "OECD.SDD.STES,DSD_STES@DF_INDSERV,",
        "JPN.M.WSDW.IX.F41.Y._Z._Z.N",
        "Dwellings started, seasonally adjusted, JPN",
        "Index, 2015=100",
        "Seasonally Adjusted",
        "housing_starts",
        "growth",
        "index",
        None,
        "leading",
        "Building work starts well before the rest of the economy turns.",
        "pct",
        "OECD Short-term statistics: industry and services",
        "Monthly",
    ),
    OecdFlowSeries(
        "OECD_SERVICES_KOR",
        "KR",
        "OECD.SDD.TPS,DSD_PRICES@DF_PRICES_ALL,",
        "KOR.M.N.CPI.IX.SERV.N._Z",
        "Consumer prices, services, KOR",
        "Index, 2015=100",
        "Not Seasonally Adjusted",
        "services_prices",
        "inflation",
        "index",
        None,
        "lagging",
        "Services prices follow wages and demand with a lag.",
        "pct",
        "OECD Consumer price indices",
        "Monthly",
    ),
    OecdFlowSeries(
        "OECD_ULC_JPN",
        "JP",
        "OECD.SDD.TPS,DSD_PDB@DF_PDB_ULC_Q,",
        "JPN.Q.ULCE._T.IX.V._Z.S.NC",
        "Unit labour cost per person employed, total economy, JPN",
        "Index, 2015=100",
        "Seasonally Adjusted",
        "unit_labour_costs",
        "inflation",
        "index",
        None,
        "lagging",
        "Labour costs per unit rise late in an upswing.",
        "pct",
        "OECD Unit labour costs, quarterly",
    ),
    OecdFlowSeries(
        "OECD_ULC_AUS",
        "AU",
        "OECD.SDD.TPS,DSD_PDB@DF_PDB_ULC_Q,",
        "AUS.Q.ULCE._T.IX.V._Z.S.NC",
        "Unit labour cost per person employed, total economy, AUS",
        "Index, 2015=100",
        "Seasonally Adjusted",
        "unit_labour_costs",
        "inflation",
        "index",
        None,
        "lagging",
        "Labour costs per unit rise late in an upswing.",
        "pct",
        "OECD Unit labour costs, quarterly",
    ),
)
OECD_FLOW_BY_ID = {s.id: s for s in OECD_FLOW_SERIES}


@dataclass(frozen=True)
class BcbSeries:
    id: str  # QuFin id: BCB_<code>
    code: int  # SGS series code
    title: str
    units: str
    adjustment: str
    concept: str
    dimension: Literal["labour", "external", "policy", "growth", "fiscal", "inflation"]
    unit_kind: str
    currency: str | None
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]
    release: str
    chained: bool = False  # published as monthly changes; stored as the index they make


# Brazil from the central bank's SGS (keyless, verified live 13 Nov 2026: both to September 2026).
# FRED has no Brazilian unemployment (LRHUTTTTBRM156S does not exist) and the OECD has no monthly
# series. 24369 is the PNAD Continua unemployment rate (moving quarter, monthly, from 2012);
# 22707 is the monthly goods trade balance in millions of US dollars. Neither is seasonally
# adjusted.
BCB_SERIES: tuple[BcbSeries, ...] = (
    BcbSeries(
        "BCB_24369", 24369, "Unemployment rate, PNAD Continua", "Percent",
        "Not Seasonally Adjusted", "unemployment_rate", "labour", "rate_percent", None,
        "lagging", "Employers hire and fire after output has already turned.", "diff",
        "IBGE PNAD Continua (via BCB SGS)",
    ),
    BcbSeries(
        "BCB_22707", 22707, "Trade balance, goods, monthly", "Millions of U.S. Dollars",
        "Not Seasonally Adjusted", "merchandise_trade_balance", "external", "amount_currency",
        "USD",
        "lagging", _TRADE_REASON, "diff", "Balance of payments (via BCB SGS)",
    ),
    BcbSeries(
        "BCB_29034", 29034, "Household debt service to income, seasonally adjusted",
        "Percent of income",
        "Seasonally Adjusted", "household_debt_service_ratio", "policy", "ratio", None,
        "leading", "A heavier debt burden squeezes later spending.", "diff",
        "BCB household indebtedness statistics",
    ),
    BcbSeries(
        "BCB_20540",
        20540,
        "Credit outstanding, companies, financial system total",
        "Millions of national currency units",
        "Not Seasonally Adjusted",
        "business_loans",
        "policy",
        "amount_currency",
        "BRL",
        "lagging",
        "Lending follows output and confirms the cycle after it has turned.",
        "pct",
        "BCB monetary and credit statistics",
    ),
    BcbSeries(
        "BCB_20570",
        20570,
        "Credit outstanding, households, non-earmarked",
        "Millions of national currency units",
        "Not Seasonally Adjusted",
        "consumer_credit",
        "policy",
        "amount_currency",
        "BRL",
        "lagging",
        "Lending follows output and confirms the cycle after it has turned.",
        "pct",
        "BCB monetary and credit statistics",
    ),
    BcbSeries(
        "BCB_7389",
        7389,
        "Vehicles sold by dealers, all types",
        "Number",
        "Not Seasonally Adjusted",
        "auto_dealer_sales",
        "growth",
        "count",
        None,
        "leading",
        "Cars are the first big purchase households put off.",
        "pct",
        "BCB economic activity indicators (Fenabrave)",
    ),
)  # fmt: skip
BCB_SERIES = (
    *BCB_SERIES,
    BcbSeries(
        "BCB_4607",
        4607,
        "Net nominal interest of the federal government, accrued",
        "Millions of national currency units",
        "Not Seasonally Adjusted",
        "government_interest_expense",
        "fiscal",
        "amount_currency",
        "BRL",
        "lagging",
        "Interest costs follow past borrowing and rates.",
        "diff",
        "BCB fiscal statistics",
    ),
    BcbSeries(
        "BCB_10844",
        10844,
        "IPCA consumer prices, services, joined from the published monthly changes",
        "Index, December 1990=100",
        "Not Seasonally Adjusted",
        "services_prices",
        "inflation",
        "index",
        None,
        "lagging",
        "Services prices follow wages and demand with a lag.",
        "pct",
        "IBGE IPCA (via BCB SGS)",
        chained=True,
    ),
    BcbSeries(
        "BCB_29023",
        29023,
        "Gross disposable household income, three-month average",
        "Millions of national currency units",
        "Not Seasonally Adjusted",
        "br_household_disposable_income",
        "growth",
        "amount_currency",
        "BRL",
        "coincident",
        "Household income moves with output and jobs.",
        "pct",
        "BCB household indebtedness statistics",
    ),
)
BCB_BY_ID = {s.id: s for s in BCB_SERIES}
BCB_COUNTRY = "BR"


@dataclass(frozen=True)
class SingStatSeries:
    id: str
    table: str
    series_no: str
    title: str
    units: str
    concept: str
    release: str


# Singapore from the Department of Statistics Table Builder (keyless, verified live 13 Nov 2026):
# table M182342, row 1 "Total Unemployment Rate, (SA)", quarterly 1992 1Q to 2026 3Q. FRED has none
# and the OECD has no monthly series for Singapore.
SINGSTAT_SERIES: tuple[SingStatSeries, ...] = (
    SingStatSeries(
        "SINGSTAT_UNE",
        "M182342",
        "1",
        "Total unemployment rate, seasonally adjusted",
        "Percent",
        "unemployment_rate",
        "SingStat Labour Force Survey",
    ),
)
SINGSTAT_BY_ID = {s.id: s for s in SINGSTAT_SERIES}
SINGSTAT_COUNTRY = "SG"

# Policy rates added on 13 Nov 2026 (BIS WS_CBPOL, current to October 2026): Chile and Colombia.
NEW_POLICY_AREAS: tuple[str, ...] = ("CL", "CO")

# Batch J, 3 Dec 2026: the European Commission's business and consumer surveys for the 23 other
# economies Eurostat carries (45 series; Malta has no industrial survey). Each was staged and
# loaded over its full history first and was current to November 2026. Distributed through
# Eurostat (CC BY 4.0, DG ECFIN notice read 2 Dec 2026). Keys are Eurostat's `geo`; Greece is `EL`.
_SURVEY_GEO: dict[str, str] = {
    "AL": "AL", "AT": "AT", "BE": "BE", "BG": "BG", "CY": "CY", "EE": "EE", "ES": "ES",
    "FI": "FI", "EL": "GR", "HR": "HR", "IE": "IE", "LT": "LT", "LU": "LU", "LV": "LV",
    "ME": "ME", "MK": "MK", "MT": "MT", "NL": "NL", "PT": "PT", "RO": "RO", "RS": "RS",
    "SI": "SI", "SK": "SK",
}  # fmt: skip
BATCH_J_BCI: dict[str, str] = {g: c for g, c in _SURVEY_GEO.items() if g != "MT"}
BATCH_J_CCI: dict[str, str] = dict(_SURVEY_GEO)
EUROSTAT_SERIES = (
    *EUROSTAT_SERIES,
    *(
        EurostatSeries(
            f"ESTAT_BCI_{geo}",
            country,
            "ei_bssi_m_r2",
            {"freq": "M", "indic": "BS-ICI-BAL", "s_adj": "SA", "geo": geo},
            f"Industrial confidence indicator, balance, seasonally adjusted, {geo}",
            _EA_BALANCE,
            "Seasonally Adjusted",
            "business_confidence",
            "growth",
            "index",
            "leading",
            "Managers act on orders and expectations before output shows it.",
            "diff",
            release="European Commission Business and consumer surveys",
        )
        for geo, country in BATCH_J_BCI.items()
    ),
    *(
        EurostatSeries(
            f"ESTAT_CCI_{geo}",
            country,
            "ei_bssi_m_r2",
            {"freq": "M", "indic": "BS-CSMCI-BAL", "s_adj": "SA", "geo": geo},
            f"Consumer confidence indicator, balance, seasonally adjusted, {geo}",
            _EA_BALANCE,
            "Seasonally Adjusted",
            "consumer_sentiment",
            "sentiment",
            "index",
            "leading",
            "Households change their plans before they change their spending.",
            "diff",
            release="European Commission Business and consumer surveys",
        )
        for geo, country in BATCH_J_CCI.items()
    ),
)
EUROSTAT_BY_ID = {s.id: s for s in EUROSTAT_SERIES}

# Balance of payments and international investment position for the EU, EFTA and candidate
# economies (HICP_GEO, so Bosnia and Moldova stay out, and without Turkey, whose latest quarter
# was a quarter behind) from Eurostat's quarterly tables, so the items BEA publishes for the US
# have the same concept in each country. Probed live on 9 Dec 2026: every selection was current to
# the second quarter of 2026 for these economies; Malta has no quarterly capital account after
# 2023 (its monthly one is current).
# `bop_c6_q` carries the current and capital accounts (credits CRE, debits DEB and balances BAL,
# total economy, with the rest of the world, millions of euro, not seasonally adjusted);
# `bop_iip6_q` carries the investment position at the end of the quarter (assets A_LE, liabilities
# L_LE, net N_LE). Goods balances are not repeated: the monthly goods trade balance is stored.
_BOP_PINS = {
    "freq": "Q",
    "currency": "MIO_EUR",
    "sector10": "S1",
    "sectpart": "S1",
    "partner": "WRL_REST",
}
_POSITION_REASON = "What a country owes abroad builds up slowly and follows the cycle."
# (id part, dataset, item, flow, title, concept, cycle, reason, change)
_BOP_ITEMS: tuple[tuple[str, str, str, str, str, str, str, str, str], ...] = (
    ("SBAL", "bop_c6_q", "S", "BAL", "Balance on services", "services_balance",
     "lagging", _BALANCE_REASON, "diff"),
    ("IN1BAL", "bop_c6_q", "IN1", "BAL", "Balance on primary income", "primary_income_balance",
     "lagging", _BALANCE_REASON, "diff"),
    ("IN2BAL", "bop_c6_q", "IN2", "BAL", "Balance on secondary income",
     "secondary_income_balance", "lagging", _BALANCE_REASON, "diff"),
    ("KABAL", "bop_c6_q", "KA", "BAL", "Balance on capital account", "capital_account_balance",
     "lagging", _BALANCE_REASON, "diff"),
    ("GCRE", "bop_c6_q", "G", "CRE", "Exports of goods", "goods_exports", "coincident",
     _FLOW_REASON, "pct"),
    ("GDEB", "bop_c6_q", "G", "DEB", "Imports of goods", "goods_imports", "coincident",
     _FLOW_REASON, "pct"),
    ("SCRE", "bop_c6_q", "S", "CRE", "Exports of services", "services_exports", "coincident",
     _FLOW_REASON, "pct"),
    ("SDEB", "bop_c6_q", "S", "DEB", "Imports of services", "services_imports", "coincident",
     _FLOW_REASON, "pct"),
    ("IIPN", "bop_iip6_q", "FA", "N_LE", "Net international investment position",
     "net_international_investment_position", "lagging", _POSITION_REASON, "diff"),
    ("IIPA", "bop_iip6_q", "FA", "A_LE", "External assets", "external_assets", "lagging",
     _POSITION_REASON, "diff"),
    ("IIPL", "bop_iip6_q", "FA", "L_LE", "External liabilities", "external_liabilities",
     "lagging", _POSITION_REASON, "diff"),
)  # fmt: skip
BOP_GEO: dict[str, str] = {iso2: geo for iso2, geo in HICP_GEO.items() if iso2 != "TR"}
# Fresher is better (9 Dec 2026): Eurostat's monthly balance of payments (`bop_c6_m`) is a quarter
# ahead of the quarterly table (September 2026 against June), so each economy and item is served
# monthly where the monthly table holds a month later than the quarterly table's latest quarter,
# and quarterly everywhere else. Croatia, Montenegro and North Macedonia publish monthly figures
# only to June, no fresher than their quarters, so they stay quarterly. Probed live: monthly to
# August or September 2026 for these 24 economies (Spain only for the income and capital
# accounts). Greece is "EL" at Eurostat.
_BOP_MONTHLY = {
    "AL", "AT", "BE", "BG", "CZ", "DE", "DK", "EE", "FI", "FR", "GR", "HU", "IT", "LT", "LU",
    "LV", "MT", "PL", "PT", "RO", "RS", "SE", "SI", "SK",
}  # fmt: skip
_BOP_MONTHLY_EXTRA = {"IN1BAL": {"ES"}, "IN2BAL": {"ES"}, "KABAL": {"ES"}}


def _bop_monthly(part: str, iso2: str) -> bool:
    return part in {p[0] for p in _BOP_ITEMS if p[1] == "bop_c6_q"} and (
        iso2 in _BOP_MONTHLY or iso2 in _BOP_MONTHLY_EXTRA.get(part, set())
    )


def _bop_series(part, dataset, item, flow, title, concept, cycle, reason, change, iso2, geo):
    monthly = _bop_monthly(part, iso2)
    return EurostatSeries(
        f"ESTAT_BOPM_{part}_{geo}" if monthly else f"ESTAT_BOP_{part}_{geo}",
        iso2,
        "bop_c6_m" if monthly else dataset,
        {
            **_BOP_PINS,
            "freq": "M" if monthly else "Q",
            "bop_item": item,
            "stk_flow": flow,
            "geo": geo,
        },
        f"{title}, {'monthly' if monthly else 'quarterly'}, {geo}",
        "Million euro",
        "Not Seasonally Adjusted",
        concept,
        "external",
        "amount_currency",
        cycle,
        reason,
        change,
        release="Eurostat Balance of payments",
        frequency="Monthly" if monthly else "Quarterly",
        currency="EUR",
    )


EUROSTAT_SERIES = (
    *EUROSTAT_SERIES,
    *(
        _bop_series(*item, iso2, geo)
        for item in _BOP_ITEMS
        for iso2, geo in BOP_GEO.items()
        if not (item[0] == "KABAL" and iso2 == "MT" and not _bop_monthly(item[0], iso2))
    ),
)
EUROSTAT_BY_ID = {s.id: s for s in EUROSTAT_SERIES}

# Retail trade volume (`sts_trtu_m`, seasonally and calendar adjusted, 2021 = 100) for the
# economies HICP_GEO lists, extending the euro area's series. Probed live on 9 Dec 2026: every
# economy was current to September or October 2026.
_NO_RETAIL = {"IS", "XK"}  # Eurostat holds no retail series for Iceland or Kosovo
_RETAIL = {"freq": "M", "indic_bt": "VOL_SLS", "nace_r2": "G47", "s_adj": "SCA", "unit": "I21"}
EUROSTAT_SERIES = (
    *EUROSTAT_SERIES,
    *(
        EurostatSeries(
            f"ESTAT_RETAIL_{geo}",
            iso2,
            "sts_trtu_m",
            {**_RETAIL, "geo": geo},
            f"Retail trade, volume of sales, seasonally and calendar adjusted, {geo}",
            "Index, 2021=100",
            "Seasonally and Calendar Adjusted",
            "retail_trade_volume",
            "growth",
            "index",
            "coincident",
            "Households spend as the cycle runs, so retail volumes move with it.",
            "pct",
            release="Eurostat Short-term business statistics: retail trade",
        )
        for iso2, geo in HICP_GEO.items()
        if iso2 not in _NO_RETAIL
    ),
)
EUROSTAT_BY_ID = {s.id: s for s in EUROSTAT_SERIES}

# Ten-year government bond yields of the EU countries (`irt_lt_mcby_m`, monthly averages in percent,
# the yields used for the euro convergence criterion). The ECB produces them; read 25 Dec 2026, its
# own table (IRS) holds the same numbers (mostly within 0.01, rounding) and starts up to four years
# later for Austria, Spain, Finland, Ireland, Italy, Luxembourg and Portugal, so Eurostat's copy is
# used. The United Kingdom's ended in April 2025 and is left out.
LTY_GEO: dict[str, str] = {
    iso2: geo
    for iso2, geo in HICP_GEO.items()
    if iso2 not in {"AL", "BA", "CH", "IS", "ME", "MK", "NO", "RS", "TR", "XK"}
}
EUROSTAT_SERIES = (
    *EUROSTAT_SERIES,
    *(
        EurostatSeries(
            f"ESTAT_LTY_{geo}",
            iso2,
            "irt_lt_mcby_m",
            {"freq": "M", "int_rt": "MCBY", "geo": geo},
            f"Government bond yield, about 10 years, monthly average, {geo}",
            "Percent per annum",
            "Not Seasonally Adjusted",
            "yield_10y",
            "policy",
            "rate_percent",
            "leading",
            "Bond yields move ahead of the cycle with expected policy rates and inflation.",
            "diff",
            release="Eurostat Long-term interest rates (EMU convergence criterion)",
        )
        for iso2, geo in LTY_GEO.items()
    ),
)
EUROSTAT_BY_ID = {s.id: s for s in EUROSTAT_SERIES}

# Employment (`namq_10_pe`, domestic concept) and household consumption (`namq_10_gdp`, P31_S14,
# chain linked volumes) of each country, extending the euro area's two series. Read 25 Dec 2026:
# every one is current and has no gap. Six give employment without the calendar adjustment.
# Switzerland's jobs come from its own office (FSO_EMPLOYMENT, rule 16). The table holds no
# employment for Albania or Turkey. Bosnia is outside the licence.
_EMP_SA_ONLY = {"CZ", "EL", "FR", "MT", "PL", "PT"}
EMP_GEO: dict[str, str] = {
    iso2: geo for iso2, geo in HICP_GEO.items() if iso2 not in {"AL", "CH", "TR", "XK"}
}
HHCONS_GEO: dict[str, str] = {
    iso2: geo for iso2, geo in HICP_GEO.items() if iso2 not in {"CH", "XK"}
}
_OWN_CURRENCY = {
    "AL": "ALL", "CZ": "CZK", "DK": "DKK", "HU": "HUF", "IS": "ISK", "MK": "MKD", "NO": "NOK",
    "PL": "PLN", "RO": "RON", "RS": "RSD", "SE": "SEK", "TR": "TRY",
}  # fmt: skip
EUROSTAT_SERIES = (
    *EUROSTAT_SERIES,
    *(
        EurostatSeries(
            f"ESTAT_EMP_{geo}",
            iso2,
            "namq_10_pe",
            {
                "freq": "Q",
                "unit": "THS_PER",
                "s_adj": "SA" if geo in _EMP_SA_ONLY else "SCA",
                "na_item": "EMP_DC",
                "geo": geo,
            },
            f"Total employment, domestic concept, {geo}",
            "Thousand persons",
            "Seasonally Adjusted" if geo in _EMP_SA_ONLY else "Seasonally and Calendar Adjusted",
            "employment",
            "labour",
            "count",
            "coincident",
            "Employment follows output with a short lag.",
            "pct",
            release="Eurostat National accounts: employment",
            frequency="Quarterly",
        )
        for iso2, geo in EMP_GEO.items()
    ),
    *(
        EurostatSeries(
            f"ESTAT_HHCONS_{geo}",
            iso2,
            "namq_10_gdp",
            {"freq": "Q", "unit": "CLV20_MNAC", "s_adj": "SCA", "na_item": "P31_S14", "geo": geo},
            f"Household final consumption, chain linked volumes (2020), {geo}",
            "Million national currency, chain linked volumes (2020)",
            "Seasonally and Calendar Adjusted",
            "real_consumer_spending",
            "growth",
            "amount_currency",
            "coincident",
            "Consumption is a large part of output and moves with it.",
            "pct",
            release="Eurostat National accounts",
            frequency="Quarterly",
            currency=_OWN_CURRENCY.get(iso2, "EUR"),
        )
        for iso2, geo in HHCONS_GEO.items()
    ),
)
EUROSTAT_BY_ID = {s.id: s for s in EUROSTAT_SERIES}

# Producer prices in industry on the domestic market (`sts_inppd_m`, 2021 = 100) by country. Read
# 25 Dec 2026: none has a gap. The domestic table is used, not the total (`sts_inpp_m`),
# because it reaches further back: 1990 against 2000 for Belgium, Czechia, Germany,
# Greece, Spain, Italy, Luxembourg and the Netherlands. Switzerland waits for its own office
# (rule 38). The tables hold nothing for Iceland or Kosovo.
# The euro area joined on 25 Dec 2026 (owner); its total stays apart as `ESTAT_EA_PPI`.
PPI_GEO: dict[str, str] = {
    iso2: geo for iso2, geo in HICP_GEO.items() if iso2 not in {"CH", "IS", "XK"}
} | {"EA": "EA21"}
EUROSTAT_SERIES = (
    *EUROSTAT_SERIES,
    *(
        EurostatSeries(
            f"ESTAT_PPI_{geo}",
            iso2,
            "sts_inppd_m",
            {
                "freq": "M", "indic_bt": "PRC_PRR_DOM", "nace_r2": "B-E36", "s_adj": "NSA",
                "unit": "I21", "geo": geo,
            },
            f"Producer prices in industry, domestic market, {geo}",
            "Index, 2021=100",
            "Not Seasonally Adjusted",
            "industrial_producer_prices",
            "inflation",
            "index",
            "coincident",
            "Factory prices follow input costs and demand as the cycle runs.",
            "pct",
            release="Eurostat Short-term business statistics: producer prices",
        )
        for iso2, geo in PPI_GEO.items()
    ),
)  # fmt: skip
EUROSTAT_BY_ID = {s.id: s for s in EUROSTAT_SERIES}

# Public finances of general government (`gov_10q_ggnfa`, `gov_10q_ggdebt`), read 26 Dec 2026: every
# series ends in 2026 Q2. Amounts are in national currency and unadjusted: every economy has them
# and four quarters add up to the year. The balance as a share of GDP is the adjusted one, the only
# form in which single quarters compare; Norway and Switzerland publish no adjusted figure. For
# euro members, years before entry are converted at the fixed rate, so all are in euro. The debt
# table has no Iceland or Switzerland; neither table has a candidate country.
FISCAL_GEO: dict[str, str] = {
    iso2: geo
    for iso2, geo in HICP_GEO.items()
    if iso2 not in {"AL", "BA", "ME", "MK", "RS", "TR", "XK"}
} | {"EA": "EA21"}
FISCAL_NSA_ONLY = {"CH", "NO"}
NO_DEBT = {"CH", "IS"}


def _public_finance(iso2: str, geo: str) -> tuple[EurostatSeries, ...]:
    money = _OWN_CURRENCY.get(iso2, "CHF" if iso2 == "CH" else "EUR")
    adjusted = "NSA" if geo in FISCAL_NSA_ONLY else "SCA"
    balance = "General government net lending (+) or borrowing (-)"
    debt = "General government consolidated gross debt at face value"
    kinds: tuple[tuple[str, str, str, str, str, bool, Literal["pct", "diff"]], ...] = (
        ("GOVBAL", "B9", "NSA", balance, "budget_balance", False, "diff"),
        ("GOVBALGDP", "B9", adjusted, balance, "budget_balance_to_gdp", True, "diff"),
        ("GOVINT", "D41PAY", "NSA", "General government interest payable",
         "government_interest_expense", False, "pct"),
        ("GOVDEBT", "GD", "", debt, "government_debt_outstanding", False, "pct"),
        ("GOVDEBTGDP", "GD", "", debt, "government_debt_to_gdp", True, "diff"),
    )  # fmt: skip
    return tuple(
        EurostatSeries(
            f"ESTAT_{key}_{geo}",
            iso2,
            "gov_10q_ggnfa" if s_adj else "gov_10q_ggdebt",
            {"freq": "Q", "unit": "PC_GDP" if ratio else "MIO_NAC", "sector": "S13"}
            | ({"s_adj": s_adj} if s_adj else {})
            | {"na_item": item, "geo": geo},
            f"{title}{', percent of GDP' if ratio else ''}, {geo}",
            "Percent of GDP" if ratio else "Million national currency",
            "Seasonally and Calendar Adjusted" if s_adj == "SCA" else "Not Seasonally Adjusted",
            concept,
            "fiscal",
            "ratio" if ratio else "amount_currency",
            "lagging",
            "Fiscal balances and debt follow the cycle (automatic stabilisers).",
            change,
            release="Eurostat Quarterly government finance"
            if s_adj
            else "Eurostat Quarterly government debt",
            frequency="Quarterly",
            currency=None if ratio else money,
        )
        for key, item, s_adj, title, concept, ratio, change in kinds
        if s_adj or iso2 not in NO_DEBT
    )


EUROSTAT_SERIES = (
    *EUROSTAT_SERIES,
    *(s for iso2, geo in FISCAL_GEO.items() for s in _public_finance(iso2, geo)),
)
EUROSTAT_BY_ID = {s.id: s for s in EUROSTAT_SERIES}

# The same table on its previous base year, for the periods before the current base begins. Values
# stay as published, so the join is a base-year break (`contract_records.BREAKS`) and no change is
# calculated across it. Sweden (25 Dec 2026): 2015 = 100 runs 1991-01 to 2023-12, 2021 = 100 from
# 2023-01; Statistics Sweden's own table has no total before 2023 on the new base either.
# Ireland (25 Dec 2026): 2021 = 100 has 2000-01 to 2005-01 and then none to 2021-01; 2015 = 100
# has every month from 2000-01 to 2023-12 and fills the 191 months between.
# Domestic producer prices (25 Dec 2026): 2010 = 100 holds the years before 2000 for seven
# countries; its ratio to 2021 = 100 moves by no more than 0.3% in the first 24 shared months.
EARLIER_BASE: dict[str, str] = {
    "ESTAT_RETAIL_SE": "I15",
    "ESTAT_RETAIL_IE": "I15",
    **{f"ESTAT_PPI_{geo}": "I10" for geo in ("AT", "BE", "EL", "IT", "LU", "NL", "SK")},
    "ESTAT_PPI_EA21": "I15",
    "ESTAT_EA_PPI": "I10",
}
# The euro area's older base years count the members of their day: 20 for 2015 = 100, 19 for
# 2010 = 100. In the first 60 shared months they stay within 0.4% (domestic) and 1.0% (total) of
# today's 21-member index, so they give 1995 to 1999 (rules 33 and 40).
EARLIER_GEO: dict[str, str] = {"ESTAT_PPI_EA21": "EA20", "ESTAT_EA_PPI": "EA19"}

# Values a publisher files under a period they do not belong to; never stored (owner, 25 Dec 2026).
# Turkey's balance of payments at the OECD opens with 1991 Q4, which holds the whole year 1991:
# goods exports are 13,593 there against 3,303 to 4,161 in the quarters of 1992.
NOT_THE_PERIOD: dict[str, frozenset[date]] = {
    # One spring survey a year before 2010: single second quarters, not a quarterly series.
    "OECD_UNEMPLOYMENT_CHE": frozenset(date(y, 4, 1) for y in range(1999, 2010)),
    **{
        f"OECD_BOP_{k}_TUR": frozenset({date(1991, 10, 1)})
        for k in ("GCRE", "GDEB", "SBAL", "SCRE", "SDEB")
    },
}


# 29 Dec 2026: close matches and stand-ins the owner chose to load with their flaws stated. The
# stand-ins sit under an indicator of their own country (app/data/stand_ins.py).
ONS_SERIES = (
    *ONS_SERIES,
    OnsSeries(
        "ONS_FZLT",
        "FZLT",
        "employmentandlabourmarket/peopleinwork/labourproductivity/timeseries/fzlt/ucst",
        "Quarterly",
        "Average labour compensation per hour worked, seasonally adjusted",
        "Index, 2024=100",
        "employment_cost_index",
        "labour",
        "index",
        None,
        "lagging",
        "Pay is set by contracts that follow prices and hiring.",
        "pct",
        seasonal_adjustment="Seasonally Adjusted",
    ),
    OnsSeries(
        "ONS_NMFX",
        "NMFX",
        "economy/governmentpublicsectorandtaxes/publicsectorfinance/timeseries/nmfx/pusf",
        "Monthly",
        "Central government net interest paid",
        "Millions of Pounds",
        "government_interest_expense",
        "fiscal",
        "amount_currency",
        "GBP",
        "lagging",
        "Interest costs follow past borrowing and rates.",
        "diff",
        seasonal_adjustment="Not Seasonally Adjusted",
    ),
    OnsSeries(
        "ONS_CAER",
        "CAER",
        "economy/grossdomesticproductgdp/timeseries/caer/qna",
        "Quarterly",
        "Gross operating surplus of corporations, seasonally adjusted",
        "Millions of Pounds",
        "gb_operating_surplus",
        "growth",
        "amount_currency",
        "GBP",
        "coincident",
        "Company earnings move with output.",
        "pct",
        seasonal_adjustment="Seasonally Adjusted",
    ),
    OnsSeries(
        "ONS_YBWI",
        "YBWI",
        "employmentandlabourmarket/peoplenotinwork/unemployment/timeseries/ybwi/lms",
        "Monthly",
        "Unemployed for over 12 months, share of all unemployed, seasonally adjusted",
        "Percent of unemployed persons",
        "gb_long_term_unemployment",
        "labour",
        "ratio",
        None,
        "lagging",
        "Spells lengthen well after a downturn starts and shorten late.",
        "diff",
        seasonal_adjustment="Seasonally Adjusted",
    ),
    OnsSeries(
        "ONS_NRJR",
        "NRJR",
        "economy/grossdomesticproductgdp/timeseries/nrjr/ukea",
        "Quarterly",
        "Real households disposable income, chained volumes, seasonally adjusted",
        "Millions of pounds, chained volumes",
        "gb_real_household_income",
        "growth",
        "amount_currency",
        "GBP",
        "coincident",
        "Household income moves with output and jobs.",
        "pct",
        seasonal_adjustment="Seasonally Adjusted",
    ),
    OnsSeries(
        "ONS_J5C4",
        "J5C4",
        "businessindustryandtrade/retailindustry/timeseries/j5c4/drsi",
        "Monthly",
        "Retail sales value: all retailers including automotive fuel, seasonally adjusted",
        "Index, base year = 100",
        "retail_food_services_sales",
        "growth",
        "index",
        None,
        "coincident",
        "Households spend as the cycle runs.",
        "pct",
        seasonal_adjustment="Seasonally Adjusted",
    ),
)
# Goods trade volumes, 29 Dec 2026: the producer before the WTO (rule 38).
ONS_SERIES = (
    *ONS_SERIES,
    OnsSeries(
        "ONS_BQKQ",
        "BQKQ",
        "economy/grossdomesticproductgdp/timeseries/bqkq/mret",
        "Monthly",
        "Trade in goods: exports, whole world, chained volume measure, seasonally adjusted",
        "Millions of pounds, chained volumes",
        "goods_export_volume",
        "external",
        "amount_currency",
        "GBP",
        "coincident",
        "Goods shipped abroad move with foreign demand in the same period.",
        "pct",
    ),
    OnsSeries(
        "ONS_BQKO",
        "BQKO",
        "economy/grossdomesticproductgdp/timeseries/bqko/mret",
        "Monthly",
        "Trade in goods: imports, whole world, chained volume measure, seasonally adjusted",
        "Millions of pounds, chained volumes",
        "goods_import_volume",
        "external",
        "amount_currency",
        "GBP",
        "coincident",
        "Goods bought from abroad move with domestic demand in the same period.",
        "pct",
    ),
)
ONS_BY_ID = {s.id: s for s in ONS_SERIES}

EUROSTAT_SERIES = (
    *EUROSTAT_SERIES,
    EurostatSeries(
        "ESTAT_MOTOR_TRADE_NO",
        "NO",
        "sts_trtu_m",
        {
            "freq": "M",
            "indic_bt": "NETTUR",
            "nace_r2": "G45",
            "s_adj": "SCA",
            "unit": "I21",
            "geo": "NO",
        },
        "Motor trade and repair turnover, value, Norway",
        "Index, 2021=100",
        "Seasonally and Calendar Adjusted",
        "auto_dealer_sales",
        "growth",
        "index",
        "coincident",
        "Cars are the first big purchase households put off.",
        "pct",
        release="Eurostat Short-term business statistics: retail trade",
        frequency="Monthly",
        currency=None,
    ),
    EurostatSeries(
        "ESTAT_WHOLESALE_NO",
        "NO",
        "sts_trtu_m",
        {
            "freq": "M",
            "indic_bt": "NETTUR",
            "nace_r2": "G46",
            "s_adj": "SCA",
            "unit": "I21",
            "geo": "NO",
        },
        "Wholesale trade turnover, value, Norway",
        "Index, 2021=100",
        "Seasonally and Calendar Adjusted",
        "wholesale_sales",
        "growth",
        "index",
        "coincident",
        "Wholesale sales move with orders and output.",
        "pct",
        release="Eurostat Short-term business statistics: retail trade",
        frequency="Monthly",
        currency=None,
    ),
    EurostatSeries(
        "ESTAT_MOTOR_TRADE_DK",
        "DK",
        "sts_trtu_m",
        {
            "freq": "M",
            "indic_bt": "NETTUR",
            "nace_r2": "G45",
            "s_adj": "SCA",
            "unit": "I21",
            "geo": "DK",
        },
        "Motor trade and repair turnover, value, Denmark",
        "Index, 2021=100",
        "Seasonally and Calendar Adjusted",
        "auto_dealer_sales",
        "growth",
        "index",
        "coincident",
        "Cars are the first big purchase households put off.",
        "pct",
        release="Eurostat Short-term business statistics: retail trade",
        frequency="Monthly",
        currency=None,
    ),
    EurostatSeries(
        "ESTAT_WHOLESALE_DK",
        "DK",
        "sts_trtu_m",
        {
            "freq": "M",
            "indic_bt": "NETTUR",
            "nace_r2": "G46",
            "s_adj": "SCA",
            "unit": "I21",
            "geo": "DK",
        },
        "Wholesale trade turnover, value, Denmark",
        "Index, 2021=100",
        "Seasonally and Calendar Adjusted",
        "wholesale_sales",
        "growth",
        "index",
        "coincident",
        "Wholesale sales move with orders and output.",
        "pct",
        release="Eurostat Short-term business statistics: retail trade",
        frequency="Monthly",
        currency=None,
    ),
    EurostatSeries(
        "ESTAT_RETAIL_VALUE_DK",
        "DK",
        "sts_trtu_m",
        {
            "freq": "M",
            "indic_bt": "NETTUR",
            "nace_r2": "G47",
            "s_adj": "SCA",
            "unit": "I21",
            "geo": "DK",
        },
        "Retail trade turnover, value, Denmark",
        "Index, 2021=100",
        "Seasonally and Calendar Adjusted",
        "retail_food_services_sales",
        "growth",
        "index",
        "coincident",
        "Households spend as the cycle runs.",
        "pct",
        release="Eurostat Short-term business statistics: retail trade",
        frequency="Monthly",
        currency=None,
    ),
    EurostatSeries(
        "ESTAT_LCI_NO",
        "NO",
        "lc_lci_r2_q",
        {
            "freq": "Q",
            "unit": "I20",
            "s_adj": "SCA",
            "nace_r2": "B-N",
            "lcstruct": "D1_D4_MD5",
            "geo": "NO",
        },
        "Labour cost index per hour worked, industry, construction and market services, Norway",
        "Index, 2020=100",
        "Seasonally and Calendar Adjusted",
        "employment_cost_index",
        "labour",
        "index",
        "lagging",
        "Pay is set by contracts that follow prices and hiring.",
        "pct",
        release="Eurostat Labour cost index",
        frequency="Quarterly",
        currency=None,
    ),
    EurostatSeries(
        "ESTAT_LTU_RATE_CH",
        "CH",
        "une_ltu_q",
        {
            "freq": "Q",
            "indic_em": "LTU",
            "s_adj": "SA",
            "sex": "T",
            "age": "Y15-74",
            "unit": "PC_ACT",
            "geo": "CH",
        },
        "Long-term unemployment, 12 months or more, Switzerland",
        "Percent",
        "Seasonally Adjusted",
        "ch_long_term_unemployment",
        "labour",
        "rate_percent",
        "lagging",
        "Spells lengthen well after a downturn starts and shorten late.",
        "diff",
        release="Eurostat Labour force survey",
        frequency="Quarterly",
        currency=None,
    ),
    EurostatSeries(
        "ESTAT_LTU_RATE_NO",
        "NO",
        "une_ltu_q",
        {
            "freq": "Q",
            "indic_em": "LTU",
            "s_adj": "SA",
            "sex": "T",
            "age": "Y15-74",
            "unit": "PC_ACT",
            "geo": "NO",
        },
        "Long-term unemployment, 12 months or more, Norway",
        "Percent",
        "Seasonally Adjusted",
        "no_long_term_unemployment",
        "labour",
        "rate_percent",
        "lagging",
        "Spells lengthen well after a downturn starts and shorten late.",
        "diff",
        release="Eurostat Labour force survey",
        frequency="Quarterly",
        currency=None,
    ),
    EurostatSeries(
        "ESTAT_LTU_RATE_DK",
        "DK",
        "une_ltu_q",
        {
            "freq": "Q",
            "indic_em": "LTU",
            "s_adj": "SA",
            "sex": "T",
            "age": "Y15-74",
            "unit": "PC_ACT",
            "geo": "DK",
        },
        "Long-term unemployment, 12 months or more, Denmark",
        "Percent",
        "Seasonally Adjusted",
        "dk_long_term_unemployment",
        "labour",
        "rate_percent",
        "lagging",
        "Spells lengthen well after a downturn starts and shorten late.",
        "diff",
        release="Eurostat Labour force survey",
        frequency="Quarterly",
        currency=None,
    ),
    EurostatSeries(
        "ESTAT_OPERATING_SURPLUS_CH",
        "CH",
        "namq_10_gdp",
        {"freq": "Q", "unit": "CP_MNAC", "s_adj": "SCA", "na_item": "B2A3G", "geo": "CH"},
        "Gross operating surplus and mixed income, whole economy, Switzerland",
        "Millions of Swiss francs",
        "Seasonally and Calendar Adjusted",
        "ch_operating_surplus",
        "growth",
        "amount_currency",
        "coincident",
        "Company earnings move with output.",
        "pct",
        release="Eurostat National accounts",
        frequency="Quarterly",
        currency="CHF",
    ),
    EurostatSeries(
        "ESTAT_COMPENSATION_CH",
        "CH",
        "namq_10_gdp",
        {"freq": "Q", "unit": "CP_MNAC", "s_adj": "SCA", "na_item": "D1", "geo": "CH"},
        "Compensation of employees, Switzerland",
        "Millions of Swiss francs",
        "Seasonally and Calendar Adjusted",
        "ch_compensation_of_employees",
        "growth",
        "amount_currency",
        "coincident",
        "Household income moves with output and jobs.",
        "pct",
        release="Eurostat National accounts",
        frequency="Quarterly",
        currency="CHF",
    ),
    EurostatSeries(
        "ESTAT_OPERATING_SURPLUS_DK",
        "DK",
        "nasq_10_nf_tr",
        {
            "freq": "Q",
            "na_item": "B2A3G",
            "sector": "S11",
            "unit": "CP_MNAC",
            "s_adj": "SCA",
            "direct": "PAID",
            "geo": "DK",
        },
        "Gross operating surplus of non-financial corporations, Denmark",
        "Millions of national currency units",
        "Seasonally and Calendar Adjusted",
        "dk_operating_surplus",
        "growth",
        "amount_currency",
        "coincident",
        "Company earnings move with output.",
        "pct",
        release="Eurostat Quarterly sector accounts",
        frequency="Quarterly",
        currency="DKK",
    ),
    EurostatSeries(
        "ESTAT_HH_INCOME_DK",
        "DK",
        "nasq_10_nf_tr",
        {
            "freq": "Q",
            "na_item": "B6G",
            "sector": "S14_S15",
            "unit": "CP_MNAC",
            "s_adj": "SCA",
            "direct": "PAID",
            "geo": "DK",
        },
        "Gross disposable income of households, Denmark",
        "Millions of national currency units",
        "Seasonally and Calendar Adjusted",
        "dk_household_disposable_income",
        "growth",
        "amount_currency",
        "coincident",
        "Household income moves with output and jobs.",
        "pct",
        release="Eurostat Quarterly sector accounts",
        frequency="Quarterly",
        currency="DKK",
    ),
)
EUROSTAT_BY_ID = {s.id: s for s in EUROSTAT_SERIES}

# Hourly labour cost of 27 more economies, 29 Dec 2026, on the definition Denmark, Norway and the
# euro area already hold: industry, construction and market services (B-N). It starts earlier than
# the version with public services in France (1998, not 2008), Austria and Sweden (2000, not 2009
# and 2008); only Germany loses a year (1997, not 1996). Malta lacks 22 quarters
# that Eurostat holds back as confidential; its statistics office publishes the index nowhere else
# (read 29 Dec 2026).
LABOUR_COST_ECONOMIES: tuple[str, ...] = (
    "AT", "BG", "CY", "CZ", "DE", "EE", "ES", "FI", "FR", "GR", "HR", "HU", "IE", "IS", "IT",
    "LT", "LU", "LV", "MT", "NL", "PL", "PT", "RO", "RS", "SE", "SI", "SK",
)  # fmt: skip
EUROSTAT_SERIES = (
    *EUROSTAT_SERIES,
    *(
        EurostatSeries(
            f"ESTAT_LCI_{HICP_GEO[iso2]}",
            iso2,
            "lc_lci_r2_q",
            {
                "freq": "Q",
                "unit": "I20",
                "s_adj": "SCA",
                "nace_r2": "B-N",
                "lcstruct": "D1_D4_MD5",
                "geo": HICP_GEO[iso2],
            },
            "Labour cost index per hour worked, industry, construction and market services, "
            f"{HICP_GEO[iso2]}",
            "Index, 2020=100",
            "Seasonally and Calendar Adjusted",
            "employment_cost_index",
            "inflation",
            "index",
            "lagging",
            "Wages are renegotiated after the cycle has turned.",
            "pct",
            release="Eurostat Labour cost index",
            frequency="Quarterly",
        )
        for iso2 in LABOUR_COST_ECONOMIES
    ),
)

# The same index for the whole economy (B-S: public administration, schools and hospitals too), an
# indicator of its own beside the business one (the owner's decision, 31 Dec 2026). The euro area's
# starts in 2010 and is not loaded.
WHOLE_LABOUR_COST_ECONOMIES = tuple(sorted((*LABOUR_COST_ECONOMIES, "DK", "NO")))
EUROSTAT_SERIES = (
    *EUROSTAT_SERIES,
    *(
        EurostatSeries(
            f"ESTAT_LABOUR_COST_{HICP_GEO[iso2]}",
            iso2,
            "lc_lci_r2_q",
            {
                "freq": "Q",
                "unit": "I20",
                "s_adj": "SCA",
                "nace_r2": "B-S",
                "lcstruct": "D1_D4_MD5",
                "geo": HICP_GEO[iso2],
            },
            "Labour cost index per hour worked, whole economy with public services, "
            f"{HICP_GEO[iso2]}",
            "Index, 2020=100",
            "Seasonally and Calendar Adjusted",
            "labour_cost_whole_economy",
            "labour",
            "index",
            "lagging",
            "Wages are renegotiated after the cycle has turned.",
            "pct",
            release="Eurostat Labour cost index",
            frequency="Quarterly",
        )
        for iso2 in WHOLE_LABOUR_COST_ECONOMIES
    ),
)
# Earlier periods the source offers and QuFin leaves out, because nobody explains their jumps.
SERVED_FROM = {"ESTAT_LABOUR_COST_EL": date(2009, 1, 1)}
EUROSTAT_BY_ID = {s.id: s for s in EUROSTAT_SERIES}

OECD_FLOW_SERIES = (
    *OECD_FLOW_SERIES,
    OecdFlowSeries(
        "OECD_IR3_CHN",
        "CN",
        "OECD.SDD.STES,DSD_STES@DF_FINMARK,",
        "CHN.M.IR3TIB.PA._Z._Z._Z._Z.N",
        "Short-term interest rate, 3-month, CHN",
        "Percent per annum",
        "Not Seasonally Adjusted",
        "yield_3m",
        "markets",
        "rate_percent",
        None,
        "leading",
        "Short rates follow policy, which moves ahead of growth.",
        "diff",
        "OECD Short-term statistics: financial market indicators",
        "Monthly",
    ),
    OecdFlowSeries(
        "OECD_PERMITS_ZAF",
        "ZA",
        "OECD.SDD.STES,DSD_STES@DF_INDSERV,",
        "ZAF.M.NODW.IX.F41.Y._Z._Z.N",
        "Dwellings permitted, seasonally adjusted, ZAF",
        "Index, 2015=100",
        "Seasonally Adjusted",
        "building_permits",
        "housing",
        "index",
        None,
        "leading",
        "Permits are issued before building work starts.",
        "pct",
        "OECD Short-term statistics: construction",
        "Monthly",
    ),
    OecdFlowSeries(
        "OECD_STARTS_DNK",
        "DK",
        "OECD.SDD.STES,DSD_STES@DF_INDSERV,",
        "DNK.M.WSDW.IX.F41.Y._Z._Z.N",
        "Dwellings started, seasonally adjusted, DNK",
        "Index, 2015=100",
        "Seasonally Adjusted",
        "housing_starts",
        "housing",
        "index",
        None,
        "leading",
        "Work on homes starts before the spending that follows it.",
        "pct",
        "OECD Short-term statistics: construction",
        "Monthly",
    ),
    OecdFlowSeries(
        "OECD_ULC_KOR",
        "KR",
        "OECD.SDD.TPS,DSD_PDB@DF_PDB_ULC_Q,",
        "KOR.Q.ULCE._T.IX.V._Z.S.NC",
        "Unit labour cost per person employed, total economy, KOR",
        "Index, 2015=100",
        "Seasonally Adjusted",
        "unit_labour_costs",
        "inflation",
        "index",
        None,
        "lagging",
        "Labour costs per unit rise late in an upswing.",
        "pct",
        "OECD Unit labour costs, quarterly",
        "Quarterly",
    ),
    OecdFlowSeries(
        "OECD_CA_MEX",
        "MX",
        "OECD.SDD.TPS,DSD_BOP@DF_BOP,",
        "MEX.WXD.CA.B.T.Q.PT_B1GQ.",
        "Current account balance, percent of GDP, MEX",
        "Percent of GDP",
        "Seasonally and calendar adjusted",
        "current_account_to_gdp",
        "external",
        "ratio",
        None,
        "lagging",
        "The external balance adjusts after the cycle has turned.",
        "diff",
        "OECD Balance of payments",
        "Quarterly",
    ),
    # Beside the Bank of Mexico's pay series, which starts in 2007. Another measure, so it is a row
    # of its own and never joined to it (rules 16, 33 and 40).
    OecdFlowSeries(
        "OECD_HOURLY_PAY_MEX",
        "MX",
        "OECD.SDD.TPS,DSD_EAR@DF_HOU_EAR,",
        "MEX.EAR.IX.Y.C.S1.M",
        "Hourly earnings in manufacturing, MEX",
        "Index, 2015=100",
        "Seasonally Adjusted",
        "mx_hourly_factory_pay",
        "labour",
        "index",
        None,
        "lagging",
        "Pay follows the labour market with a lag.",
        "pct",
        EARNINGS_RELEASE,
        "Monthly",
    ),
)
OECD_FLOW_BY_ID = {s.id: s for s in OECD_FLOW_SERIES}
