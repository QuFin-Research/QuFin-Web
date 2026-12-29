"""Candidate sources: series that publish a pair another series serves (rules 37 and 38).

A candidate is loaded without being served (`staged`, Part 0) so its release timing can be measured
against the series that serves the pair, over a release cycle. It is not in the catalog: nothing
refreshes it as a served series, the API never returns it, and the duplicate check and the scorecard
leave it out. If it wins, a reviewed pull request adds it to the catalog and records the source
decision (rules 26 and 38).

The registry holds the pairs the measures still decide: the United States and every economy
Eurostat does not serve. Slice 1 staged 32 IMF consumer price series for the pairs moved to
Eurostat's HICP on 19 Nov 2026; rule 38's *Bloc aggregator first* (v3.5) makes Eurostat the source
of those pairs whatever the IMF's timing, so they were removed. Candidates are added here as other
pairs are measured.
"""

from dataclasses import dataclass
from typing import Any

from app.data.bis_ids import MEASURES
from app.data.gap_ids import _GDP, _UNE, HICP_GEO
from app.data.indicator_concepts import BIS_CONCEPT, SERIES_CONCEPTS
from app.data.macro_ids import ISO3_TO_ISO2
from app.data.wto_ids import ECONOMIES
from app.domain.source_selection import Producer

PREFIX = "CAND_"


@dataclass(frozen=True)
class Candidate:
    id: str  # CAND_<SOURCE>_<MEASURE>_<AREA>: never a catalog id
    country: str  # ISO 3166 alpha-2
    concept: str
    source: str
    producer: Producer  # how native it is for this economy (Part 0)
    area: str  # the source's own area code
    serves: str  # the series serving the pair now
    flow: str  # the source's dataset
    key: str  # the source's series key (FRED: the series id)
    months: int = 1  # months in a period: 1 monthly, 3 quarterly
    # A gap candidate has nothing to be timed against (`serves` is empty) and describes
    # itself; one that is timed copies its description from the series it serves.
    title: str = ""
    units: str = ""
    adjustment: str = ""
    dimension: str = ""
    cycle: str = ""
    frequency: str = "Monthly"
    measure: str = ""  # BIS: the measure code that says its version, units and release rule


CANDIDATES: tuple[Candidate, ...] = (
    # The United States' commercial property prices: the BIS serves the pair (provisional since
    # 19 Nov 2026); FRED's copy of the IMF's financial soundness indicator is the rival (rule 38).
    Candidate(
        id="CAND_FRED_CPP_US",
        country="US",
        concept="commercial_property_prices",
        source="fred",
        producer="bloc",
        area="US",
        serves="BIS_CPP_US",
        flow="",
        key="COMREPUSQ159N",
        months=3,
    ),
)

# FRED serves these United States series, chosen under the retired rule 17 (FRED first). The BLS is
# the original producer of each; its own series (ids checked live on 21 Nov 2026) is the candidate.
# FRED series id -> (BLS series id, months in a period).
_BLS_RIVALS: dict[str, tuple[str, int]] = {
    "PAYEMS": ("CES0000000001", 1),  # all employees, total nonfarm
    "UNRATE": ("LNS14000000", 1),  # unemployment rate
    "UEMPMEAN": ("LNS13008275", 1),  # average weeks unemployed
    "AWHMAN": ("CES3000000007", 1),  # average weekly hours, manufacturing
    "CPIAUCSL": ("CUSR0000SA0", 1),  # CPI, all items
    "CPILFESL": ("CUSR0000SA0L1E", 1),  # CPI, all items less food and energy
    "CUSR0000SAS": ("CUSR0000SAS", 1),  # CPI, services
    "PPIFIS": ("WPSFD4", 1),  # PPI, final demand
    "JTSJOL": ("JTS000000000000000JOL", 1),  # job openings
    "JTSQUR": ("JTS000000000000000QUR", 1),  # quits rate
    "ECIALLCIV": ("CIS1010000000000I", 3),  # employment cost index, civilian (quarterly)
}
CANDIDATES = (
    *CANDIDATES,
    *(
        Candidate(
            id=f"{PREFIX}BLS_{fred_id}_US",
            country="US",
            concept=SERIES_CONCEPTS[("US", fred_id)],
            source="bls",
            producer="original",
            area="US",
            serves=fred_id,
            flow="",
            key=bls_id,
            months=months,
        )
        for fred_id, (bls_id, months) in _BLS_RIVALS.items()
    ),
)

# Gaps the discovery probe found on 21 Nov 2026 (`discover`, rule 34): series a source publishes
# currently for an economy QuFin holds nothing for. Each is loaded as `staged`, never served, until
# a reviewed pull request verifies its eligibility (rules 26 and 34). Eurostat's economies are
# Eurostat's to serve (rule 38, Bloc aggregator first); the OECD fills the others.
_ESTAT_CORE: tuple[str, ...] = ()
_ESTAT_IP = ("BE",)
_OECD_CORE: dict[str, str] = {}  # Australia moved to the ABS
_OECD_IP = {"CL": "CHL"}  # Mexico and Brazil served on 26 Dec 2026 (`FX_FLOWS`)
_OECD_MONEY = {
    "HU": "HUN",
    "IS": "ISL",
    "CO": "COL",
}


def _estat_key(geo_filters: dict[str, str]) -> str:
    return ",".join(f"{k}={v}" for k, v in geo_filters.items())


_CORE = {"freq": "M", "unit": "RCH_A", "coicop18": "TOT_X_NRG_FOOD"}
_IP = {"freq": "M", "indic_bt": "PRD", "nace_r2": "B-D", "s_adj": "SCA", "unit": "I21"}
_OECD_FLOW = "OECD.SDD.STES,DSD_STES@"
GAP_CANDIDATES: tuple[Candidate, ...] = (
    *(
        Candidate(
            id=f"{PREFIX}ESTAT_CORE_{iso2}",
            country=iso2,
            concept="core_consumer_prices",
            source="eurostat",
            producer="bloc",
            area=HICP_GEO[iso2],
            serves="",
            flow="prc_hicp_minr",
            key=_estat_key({**_CORE, "geo": HICP_GEO[iso2]}),
            title=f"HICP excluding energy, food, alcohol and tobacco: annual rate, {iso2}",
            units="Percentage change",
            adjustment="Not Seasonally Adjusted",
            dimension="inflation",
            cycle="lagging",
        )
        for iso2 in _ESTAT_CORE
    ),
    *(
        Candidate(
            id=f"{PREFIX}ESTAT_IP_{iso2}",
            country=iso2,
            concept="industrial_production",
            source="eurostat",
            producer="bloc",
            area=HICP_GEO[iso2],
            serves="",
            flow="sts_inpr_m",
            key=_estat_key({**_IP, "geo": HICP_GEO[iso2]}),
            title=f"Production in industry, seasonally and calendar adjusted, {iso2}",
            units="Index, 2021=100",
            adjustment="Seasonally and Calendar Adjusted",
            dimension="growth",
            cycle="coincident",
        )
        for iso2 in _ESTAT_IP
    ),
    *(
        Candidate(
            id=f"{PREFIX}OECD_CORE_{iso3}",
            country=iso2,
            concept="core_consumer_prices",
            source="oecd",
            producer="global",
            area=iso3,
            serves="",
            flow="OECD.SDD.TPS,DSD_PRICES@DF_PRICES_ALL,",
            key=f"{iso3}.M.N.CPI.IX._TXCP01_NRG.N._Z",
            title=f"CPI excluding food and energy, index, {iso2}",
            units="Index",
            adjustment="Not Seasonally Adjusted",
            dimension="inflation",
            cycle="lagging",
        )
        for iso2, iso3 in _OECD_CORE.items()
    ),
    *(
        Candidate(
            id=f"{PREFIX}OECD_IP_{iso3}",
            country=iso2,
            concept="industrial_production",
            source="oecd",
            producer="global",
            area=iso3,
            serves="",
            flow=f"{_OECD_FLOW}DF_INDSERV,",
            key=f"{iso3}.M.PRVM.IX.BTE.Y._Z._Z.N",
            title=f"Production volume, industry excluding construction, {iso2}",
            units="Index",
            adjustment="Seasonally Adjusted",
            dimension="growth",
            cycle="coincident",
        )
        for iso2, iso3 in _OECD_IP.items()
    ),
    *(
        Candidate(
            id=f"{PREFIX}OECD_MONEY_{iso3}",
            country=iso2,
            concept="money_supply",
            source="oecd",
            producer="global",
            area=iso3,
            serves="",
            flow=f"{_OECD_FLOW}DF_MONAGG,",
            key=f"{iso3}.M.MABM.XDC._Z.Y._Z._Z.N",
            title=f"Broad money, national currency, {iso2}",
            units="National currency",
            adjustment="Seasonally Adjusted",
            dimension="policy",
            cycle="leading",
        )
        for iso2, iso3 in _OECD_MONEY.items()
    ),
)
CANDIDATES = (*CANDIDATES, *GAP_CANDIDATES)

# Gaps the second discovery sweep found on 21 Nov 2026 (rule 34): series the BIS or the OECD
# publishes currently for an economy QuFin holds nothing for. The 98 BIS series on six served
# measures were promoted on 22 Nov 2026 (`_BATCH_A` in `bis_ids.py`); the BIS ones left here were
# held back (Russia, the United States, missing or stale periods). Batch B (22 Nov 2026) promoted
# the Eurostat core HICP (33) and industrial production (29) and the OECD survey series (10)
# (`BATCH_B_*` in `gap_ids.py`, `_OECD_BATCH_B` in `macro_catalog.py`); Belgium's production, a
# month behind, stays staged. Loaded as `staged`, never served,
# until a reviewed pull request verifies eligibility (rules 26 and 34). An economy Eurostat serves
# is left out where Eurostat also publishes the indicator (residential property prices, business
# and consumer confidence, unemployment): that is Eurostat's to serve (rule 38).
_BIS_GAP = {
    "CBPOL": ("RU",),
    "NEER": ("RU",),
    "REER": ("RU",),
    "CREDIT": ("RU",),
    "CREDGAP": ("RU",),
    "SPP": (
        "RU",
        "CL",
    ),
    "TCHH": ("RU",),
    "DSRP": ("RU",),
    "GLIUSD": ("RU",),
    "CBTA": (
        "KR",
        "ID",
        "KW",
        "IL",
    ),
    "IDS": (
        "RU",
        "KW",
        "OM",
        "KH",
        "KE",
        "LI",
        "NG",
        "CG",
    ),
    "DSSNFC": (
        "LV",
        "LT",
    ),
}
_OECD_SURVEY_GAP: dict[str, dict[str, str]] = {}
_OECD_SURVEY = {  # concept -> (OECD measure, title, dimension)
    "leading_index": ("LI", "Composite leading indicator", "growth"),
    "business_confidence": ("BCICP", "Business confidence indicator", "growth"),
    "consumer_sentiment": ("CCICP", "Consumer confidence indicator", "sentiment"),
}


def _bis_area(iso2: str) -> str:
    return "XM" if iso2 == "EA" else iso2


BIS_GAP_CANDIDATES: tuple[Candidate, ...] = tuple(
    Candidate(
        id=f"{PREFIX}BIS_{code}_{iso2}",
        country=iso2,
        concept=BIS_CONCEPT[code],
        source="bis",
        producer="global",
        area=_bis_area(iso2),
        serves="",
        flow=MEASURES[code].flow,
        key=MEASURES[code].key.format(areas=_bis_area(iso2)),
        months=1 if MEASURES[code].frequency == "Monthly" else 3,
        title=f"{MEASURES[code].title}, {iso2}",
        units=MEASURES[code].units,
        adjustment=MEASURES[code].seasonal_adjustment,
        dimension=MEASURES[code].dimension,
        cycle=MEASURES[code].cycle,
        frequency=MEASURES[code].frequency,
        measure=code,
    )
    for code, economies in _BIS_GAP.items()
    for iso2 in economies
)
OECD_SURVEY_GAP_CANDIDATES: tuple[Candidate, ...] = tuple(
    Candidate(
        id=f"{PREFIX}OECD_{measure}_{iso3}",
        country=iso2,
        concept=concept,
        source="oecd",
        producer="global",
        area=iso3,
        serves="",
        flow="OECD.SDD.STES,DSD_STES@DF_CLI,",
        key=f"{iso3}.M.{measure}.IX..AA.IX..H",
        title=f"{title} (amplitude adjusted), {iso2}",
        units="Index, long-term average = 100",
        adjustment="Amplitude Adjusted (OECD)",
        dimension=dimension,
        cycle="leading",
        measure=measure,
    )
    for concept, (measure, title, dimension) in _OECD_SURVEY.items()
    for iso2, iso3 in _OECD_SURVEY_GAP.get(concept, {}).items()
)
CANDIDATES = (*CANDIDATES, *BIS_GAP_CANDIDATES, *OECD_SURVEY_GAP_CANDIDATES)
CANDIDATE_BY_ID = {c.id: c for c in CANDIDATES}


# Trade, the current account and real GDP (probe of 21 Nov 2026, rule 34): economies QuFin holds
# nothing for. Eurostat's economies are Eurostat's where it publishes (rule 38); the OECD fills
# the others. The OECD balances remain staged pending source and reuse review. Eurostat's 24 goods
# balances are declared in batch E for the eligibility PR, but remain staged here until that PR is
# reviewed and merged. The balances are monthly in euros for Eurostat and quarterly in
# exchange-rate-converted US dollars for the OECD. The goods-and-services balance of Eurostat's
# economies waits for a Eurostat probe. Real GDP and current account were promoted on 22 Nov 2026
# (batch C: `BATCH_C_*` in `gap_ids.py`); OECD real GDP and current account were promoted on
# 22 Nov 2026 (batch D, `OECD_FLOW_SERIES` in `gap_ids.py`).
# Eurostat's 24 goods balances are served live (batch E, `ESTAT_TRADE_*`); their staged copies were
# removed on 3 Dec 2026 (rule 16).
_ESTAT_FLOWS = {
    "current_account_to_gdp": {"TR": "TR"},  # a quarter behind the other economies
}
# India's staged copies became served series on 24 Dec 2026 (`INDIA_FLOWS` in `gap_ids.py`).
_OECD_FLOWS = {
    "merchandise_trade_balance": {
        "US": "USA",
        "EA": "EA",
        "CH": "CHE",
        "NO": "NOR",
        "CN": "CHN",
        "MX": "MEX",
        "TR": "TUR",
        "ZA": "ZAF",
        "KR": "KOR",
        "AR": "ARG",
        "ID": "IDN",
        "RU": "RUS",
        "SA": "SAU",
        "IS": "ISL",
        "IL": "ISR",
        "CL": "CHL",
        "CO": "COL",
    },
    "trade_balance": {
        "JP": "JPN",
        "CA": "CAN",
        "AU": "AUS",
        "BR": "BRA",
        "AR": "ARG",
        "ID": "IDN",
        "RU": "RUS",
        "SA": "SAU",
        "CL": "CHL",
        "CO": "COL",
    },
}


def _k(*parts: str) -> str:
    return ".".join(parts)


# concept -> Eurostat (series code, dataset, filters, units, adjustment, dimension, cycle, title)
_ESTAT_FLOW_SPEC = {
    "real_gdp": (
        "GDP",
        "namq_10_gdp",
        {"freq": "Q", "unit": "CLV20_MNAC", "s_adj": "SCA", "na_item": "B1GQ"},
        "National currency, chain linked volumes (2020)",
        "Seasonally and Calendar Adjusted",
        "growth",
        "coincident",
        "Real GDP, chain linked volumes",
    ),
    "current_account_to_gdp": (
        "CA",
        "ei_bpm6ca_q",
        {
            "freq": "Q",
            "unit": "PC_GDP",
            "s_adj": "NSA",
            "sector10": "S1",
            "sectpart": "S1",
            "partner": "WRL_REST",
            "stk_flow": "BAL",
            "bop_item": "CA",
        },
        "Percent of GDP",
        "Not Seasonally Adjusted",
        "external",
        "lagging",
        "Current account balance, percent of GDP",
    ),
    "merchandise_trade_balance": (
        "TRADE",
        "ei_eteu27_2020_m",
        {
            "freq": "M",
            "stk_flow": "BAL_RT",
            "unit": "MIO-EUR-SA",
            "partner": "WORLD",
            "indic": "ET-T",
        },
        "Million euro",
        "Seasonally and Working Day Adjusted",
        "external",
        "lagging",
        "Trade balance with the world",
    ),
}
# concept -> OECD (series code, flow, key template, units, dimension, cycle, title)
_OECD_BOP_FLOW = "OECD.SDD.TPS,DSD_BOP@DF_BOP,"
_OECD_FLOW_SPEC = {
    "real_gdp": (
        "GDP",
        "OECD.SDD.NAD,DSD_NAMAIN1@DF_QNA_EXPENDITURE_NATIO_CURR,",
        _k("Q", "Y", "{a}", "S1", "S1", "B1GQ", "", "", "", "XDC", "L", "N", ""),
        "National currency, chained volumes",
        "growth",
        "coincident",
        "Real GDP, chained volumes, seasonally adjusted",
    ),
    "current_account_to_gdp": (
        "CA",
        _OECD_BOP_FLOW,
        _k("{a}", "WXD", "CA", "B", "T", "Q", "PT_B1GQ", ""),
        "Percent of GDP",
        "external",
        "lagging",
        "Current account balance, percent of GDP",
    ),
    "merchandise_trade_balance": (
        "TRADE",
        _OECD_BOP_FLOW,
        _k("{a}", "WXD", "G", "B", "T", "Q", "USD_EXC", "N"),
        "Millions of US dollars, exchange-rate converted",
        "external",
        "lagging",
        "Balance of goods, balance of payments basis",
    ),
    "trade_balance": (
        "TRADEGS",
        _OECD_BOP_FLOW,
        _k("{a}", "WXD", "G_S", "B", "T", "Q", "USD_EXC", "N"),
        "US dollars",
        "external",
        "lagging",
        "Balance of goods and services, balance of payments basis",
    ),
}
_QUARTERLY_FLOWS = {"real_gdp", "current_account_to_gdp"}

FLOW_GAP_CANDIDATES: tuple[Candidate, ...] = (
    *(
        Candidate(
            id=f"{PREFIX}ESTAT_{code}_{iso2}",
            country=iso2,
            concept=concept,
            source="eurostat",
            producer="bloc",
            area=geo,
            serves="",
            flow=dataset,
            key=_estat_key({**filters, "geo": geo}),
            months=3 if concept in _QUARTERLY_FLOWS else 1,
            title=f"{title}, {iso2}",
            units=units,
            adjustment=adjustment,
            dimension=dimension,
            cycle=cycle,
            frequency="Quarterly" if concept in _QUARTERLY_FLOWS else "Monthly",
        )
        for concept, economies in _ESTAT_FLOWS.items()
        for code, dataset, filters, units, adjustment, dimension, cycle, title in [
            _ESTAT_FLOW_SPEC[concept]
        ]
        for iso2, geo in economies.items()
    ),
    *(
        Candidate(
            id=f"{PREFIX}OECD_{code}_{area}",
            country=iso2,
            concept=concept,
            source="oecd",
            producer="global",
            area=area,
            serves="",
            flow=flow,
            key=key.format(a=area),
            months=3,
            title=f"{title}, {iso2}",
            units=units,
            adjustment="As published by the OECD",
            dimension=dimension,
            cycle=cycle,
            frequency="Quarterly",
        )
        for concept, economies in _OECD_FLOWS.items()
        for code, flow, key, units, dimension, cycle, title in [_OECD_FLOW_SPEC[concept]]
        for iso2, area in economies.items()
    ),
)
CANDIDATES = (*CANDIDATES, *FLOW_GAP_CANDIDATES)

# These were staged on 29 Nov 2026 before Eurostat was selected under rule 38. Keep the definitions
# as review evidence, but do not register them for recurring staging after the source decision.
EURO_AREA_CANDIDATES: tuple[Candidate, ...] = (
    Candidate(
        id="CAND_ESTAT_UNE_EA21",
        country="EA",
        concept="unemployment_rate",
        source="eurostat",
        producer="bloc",
        area="EA21",
        serves="",
        flow="une_rt_m",
        key=_estat_key({**_UNE, "geo": "EA21"}),
        title="Unemployment rate, seasonally adjusted, total, EA21",
        units="Percent",
        adjustment="Seasonally Adjusted",
        dimension="labour",
        cycle="lagging",
    ),
    Candidate(
        id="CAND_OECD_UNE_EA",
        country="EA",
        concept="unemployment_rate",
        source="oecd",
        producer="global",
        area="EA",
        serves="",
        flow="OECD.SDD.TPS,DSD_LFS@DF_IALFS_UNE_M,",
        key="EA.UNE_LF_M.PT_LF_SUB._Z.Y._T.Y_GE15._Z.M",
        title="Unemployment rate, Euro Area",
        units="Percent",
        adjustment="Seasonally Adjusted",
        dimension="labour",
        cycle="lagging",
    ),
    Candidate(
        id="CAND_ESTAT_GDP_EA21",
        country="EA",
        concept="real_gdp",
        source="eurostat",
        producer="bloc",
        area="EA21",
        serves="",
        flow="namq_10_gdp",
        key=_estat_key({**_GDP, "geo": "EA21"}),
        months=3,
        title="Real GDP, chain linked volumes (2020), seasonally and calendar adjusted, EA21",
        units="National currency, chain linked volumes (2020)",
        adjustment="Seasonally and Calendar Adjusted",
        dimension="growth",
        cycle="coincident",
        frequency="Quarterly",
    ),
)
CANDIDATE_BY_ID = {c.id: c for c in CANDIDATES}


# Eurostat's business and consumer surveys (probe of 30 Nov 2026, rule 34): the economies Eurostat
# serves that hold no confidence series. The European Commission's harmonised surveys
# (`ei_bssi_m_r2`, monthly, seasonally adjusted balances): the industrial confidence indicator
# stands in for business confidence and the consumer confidence indicator for the OECD's
# consumer confidence. Staged only; the scales differ from the OECD's index (long-term average
# 100), so the comparison notice applies. Switzerland, Iceland, Norway and Kosovo have no data
# there; Malta's business series was a month behind.
_ESTAT_SURVEYS = {
    "business_confidence": (
        {
            "AL": "AL",
            "AT": "AT",
            "BE": "BE",
            "BG": "BG",
            "CY": "CY",
            "EE": "EE",
            "ES": "ES",
            "FI": "FI",
            "GR": "EL",
            "HR": "HR",
            "IE": "IE",
            "LT": "LT",
            "LU": "LU",
            "LV": "LV",
            "ME": "ME",
            "MK": "MK",
            "NL": "NL",
            "PT": "PT",
            "RO": "RO",
            "RS": "RS",
            "SI": "SI",
            "SK": "SK",
        }
    ),
    "consumer_sentiment": (
        {
            "AL": "AL",
            "AT": "AT",
            "BE": "BE",
            "BG": "BG",
            "CY": "CY",
            "EE": "EE",
            "ES": "ES",
            "FI": "FI",
            "GR": "EL",
            "HR": "HR",
            "IE": "IE",
            "LT": "LT",
            "LU": "LU",
            "LV": "LV",
            "ME": "ME",
            "MK": "MK",
            "MT": "MT",
            "NL": "NL",
            "PT": "PT",
            "RO": "RO",
            "RS": "RS",
            "SI": "SI",
            "SK": "SK",
        }
    ),
}
_ESTAT_SURVEY_SPEC = {
    "business_confidence": (
        "BCI", "BS-ICI-BAL", "Industrial confidence indicator, balance, seasonally adjusted",
        "growth",
    ),
    "consumer_sentiment": (
        "CCI", "BS-CSMCI-BAL", "Consumer confidence indicator, balance, seasonally adjusted",
        "sentiment",
    ),
}  # fmt: skip
# The 45 Eurostat survey candidates were served on 3 Dec 2026 (batch J, `ESTAT_BCI_*` and
# `ESTAT_CCI_*` in `gap_ids.py`); their staged copies were removed (rule 16).
SURVEY_GAP_CANDIDATES: tuple[Candidate, ...] = ()
CANDIDATES = (*CANDIDATES, *SURVEY_GAP_CANDIDATES)
CANDIDATE_BY_ID = {c.id: c for c in CANDIDATES}


# Euro-area analogues of the US scorecard's indicators (probe of 30 Nov 2026, rule 34): the euro
# area as a whole. The seven Eurostat ones were promoted on 2 Dec 2026 (`ESTAT_EA_*` in
# `gap_ids.py`) and the ECB's four (the AAA yield curve and CISS, `YC.*` and `CISS.*` in
# `macro_catalog.py`) on 2 Dec 2026 once the ECB's terms were read (rule 7): none is left staged.
EA_ANALOGUE_CANDIDATES: tuple[Candidate, ...] = ()  # all served (batches H and I)
CANDIDATES = (*CANDIDATES, *EA_ANALOGUE_CANDIDATES)
CANDIDATE_BY_ID = {c.id: c for c in CANDIDATES}


# The IMF's finds of the probe of 5 Dec 2026 (rule 34), staged and never served: an economy the
# IMF publishes and no source served. The IMF's own labels were read from its data messages
# (rule 12): in the national accounts `PRICE_TYPE` Q is constant prices and V current prices, and
# `MFS166` is "Monetary policy-related, Rate". The IMF's terms limit some commercial reuse
# (`docs/licence-register.md`), so none of these is served until the IMF has answered.
_IMF_NAME = "IMF.STA"
_IMF_UNEMPLOYMENT = {"RUS": "M"}  # New Zealand is served by Stats NZ
_IMF_REAL_GDP = ("AUS", "ARG", "IDN", "CHL")
_IMF_POLICY_RATE = ("QAT", "ARM", "AZE", "BLR", "MDA", "GHA")
_IMF_CPI = ("KWT",)  # latest month July 2026: staged to watch it catch up


def _imf_candidate(area: str, measure: str, concept: str, **fields: Any) -> Candidate:
    return Candidate(
        id=f"{PREFIX}IMF_{measure}_{area}",
        country=ISO3_TO_ISO2[area],
        concept=concept,
        source="imf",
        producer="global",
        area=area,
        serves="",
        **fields,
    )


IMF_GAP_CANDIDATES: tuple[Candidate, ...] = (
    *(
        _imf_candidate(
            area,
            "UNE",
            "unemployment_rate",
            flow="LS",
            key=f"{area}.U.PT.{freq}",
            months=1 if freq == "M" else 3,
            frequency="Monthly" if freq == "M" else "Quarterly",
            title=f"Unemployment rate, {ISO3_TO_ISO2[area]}",
            units="Percent",
            adjustment="As published by the IMF",
            dimension="labour",
            cycle="lagging",
        )
        for area, freq in _IMF_UNEMPLOYMENT.items()
    ),
    *(
        _imf_candidate(
            area,
            "RGDP",
            "real_gdp",
            flow="QNEA",
            key=f"{area}.B1GQ.Q.SA.XDC.Q",
            months=3,
            frequency="Quarterly",
            title=f"Real GDP (constant prices, seasonally adjusted), {ISO3_TO_ISO2[area]}",
            units="National currency, constant prices",
            adjustment="Seasonally Adjusted",
            dimension="growth",
            cycle="coincident",
        )
        for area in _IMF_REAL_GDP
    ),
    *(
        _imf_candidate(
            area,
            "POLICY",
            "policy_rate",
            flow="MFS_IR",
            key=f"{area}.MFS166_RT_PT_A_PT.M",
            frequency="Monthly",
            title=f"Monetary policy-related rate, {ISO3_TO_ISO2[area]}",
            units="Percent per annum",
            adjustment="Not Seasonally Adjusted",
            dimension="policy",
            cycle="leading",
        )
        for area in _IMF_POLICY_RATE
    ),
    *(
        _imf_candidate(
            area,
            "CPI",
            "consumer_prices",
            flow="IMF.STA,CPI,5.0.0",
            key=f"{area}.CPI._T.YOY_PCH_PA_PT.M",
            frequency="Monthly",
            title=f"Consumer prices (all items, annual rate of change), {ISO3_TO_ISO2[area]}",
            units="Percentage change",
            adjustment="Not Seasonally Adjusted",
            dimension="inflation",
            cycle="lagging",
        )
        for area in _IMF_CPI
    ),
)
CANDIDATES = (*CANDIDATES, *IMF_GAP_CANDIDATES)
CANDIDATE_BY_ID = {c.id: c for c in CANDIDATES}

# Eurostat's quarterly labour cost index, the nearest equivalent of the US Employment Cost Index
# (probe of 12 Dec 2026). Total hourly labour cost (compensation plus taxes minus subsidies),
# industry, construction and services, seasonally and calendar adjusted, index 2020=100: current
# to 2026 Q2 for these 29 economies. The euro area waits on its own candidate. Staged only: the
# definitions differ in one respect (the Eurostat total includes taxes less subsidies, the US
# index does not) and a reviewed pull request must verify eligibility (rules 12, 26 and 34).
_ESTAT_LCI = [
    "AT",
    "BG",
    "CY",
    "CZ",
    "DE",
    "DK",
    "EE",
    "ES",
    "FI",
    "FR",
    "GR",
    "HR",
    "HU",
    "IE",
    "IS",
    "IT",
    "LT",
    "LU",
    "LV",
    "MT",
    "NL",
    "NO",
    "PL",
    "PT",
    "RO",
    "RS",
    "SE",
    "SI",
    "SK",
]
_LCI_KEY = {"freq": "Q", "s_adj": "SCA", "unit": "I20", "nace_r2": "B-S", "lcstruct": "D1_D4_MD5"}
LABOUR_COST_CANDIDATES: tuple[Candidate, ...] = tuple(
    Candidate(
        id=f"{PREFIX}ESTAT_LCI_{iso2}",
        country=iso2,
        concept="employment_cost_index",
        source="eurostat",
        producer="bloc",
        area=HICP_GEO[iso2],
        serves="",
        flow="lc_lci_r2_q",
        key=_estat_key({**_LCI_KEY, "geo": HICP_GEO[iso2]}),
        months=3,
        frequency="Quarterly",
        title=f"Labour cost index, total hourly labour cost, whole economy, {iso2}",
        units="Index, 2020=100",
        adjustment="Seasonally and calendar adjusted",
        dimension="labour",
        cycle="lagging",
    )
    for iso2 in _ESTAT_LCI
)
CANDIDATES = (*CANDIDATES, *LABOUR_COST_CANDIDATES)
CANDIDATE_BY_ID = {c.id: c for c in CANDIDATES}


# The producers' own goods trade volumes, read on 29 Dec 2026, for eight economies whose pair the
# WTO also publishes (`wto_ids.py`). Each is monthly, or the producer behind the WTO's figure, and
# Eurostat publishes no volume index for Norway, so the measures of rule 38 decide. Findings: the
# assumptions register.
# economy -> (source, dataset, export key, import key, months in a period, units, adjustment)
_ADJUSTED, _NOT_ADJUSTED = "Seasonally Adjusted", "Not Seasonally Adjusted"
_ONS_TRADE = "economy/grossdomesticproductgdp/timeseries"
_TRADE_VOLUMES: dict[str, tuple[str, str, str, str, int, str, str]] = {
    "JPN": ("boj", "rs_reri", "Real exports", "Real imports", 1, "Index 2020=100", _ADJUSTED),
    "GBR": (
        "ons",
        "MRET",
        f"{_ONS_TRADE}/bqkq/mret",
        f"{_ONS_TRADE}/bqko/mret",
        1,
        "Million pounds, chained volume measure",
        _ADJUSTED,
    ),
    "HKG": ("censtatd", "410-510", "02:QI_TX", "01:QI_IM", 1, "Index 2024=100", _NOT_ADJUSTED),
    "MYS": (
        "dosm",
        "tradeidx",
        "exports_volume",
        "imports_volume",
        1,
        "Index 2010=100",
        "Adjustment not stated by the producer",
    ),
    "SGP": (
        "singstat",
        "M451482",
        "3",
        "2",
        1,
        "Million Singapore dollars at 2023 prices",
        _ADJUSTED,
    ),
    "USA": (
        "census",
        "FT-900 historical",
        "realexp",
        "realimp",
        1,
        "Million US dollars, chained 2017 prices",
        _ADJUSTED,
    ),
    "NZL": (
        "statsnz",
        "overseas-trade-indexes",
        "OTVQ.SES2E91S",
        "OTVQ.SIS2I91S",
        3,
        "Index June 2002 quarter=1000",
        _ADJUSTED,
    ),
    "NOR": ("ssb", "08241", "2", "1", 3, "Index 2000=100", _ADJUSTED),
}

TRADE_VOLUME_CANDIDATES: tuple[Candidate, ...] = tuple(
    Candidate(
        id=f"{PREFIX}{source.upper()}_{flow}_VOLUME_{iso3}",
        country=ECONOMIES[iso3][0],
        concept=f"goods_{flow.lower()}_volume",
        source=source,
        producer="original",
        area=iso3,
        serves=f"WTO_{flow}_VOLUME_{iso3}",
        flow=dataset,
        key=key,
        months=months,
        title=f"Goods {flow.lower()}s, volume, {ECONOMIES[iso3][0]}",
        units=units,
        adjustment=adjustment,
        dimension="external",
        cycle="coincident",
        frequency="Monthly" if months == 1 else "Quarterly",
    )
    for iso3, (source, dataset, exports, imports, months, units, adjustment) in (
        _TRADE_VOLUMES.items()
    )
    for flow, key in (("EXPORT", exports), ("IMPORT", imports))
)
CANDIDATES = (*CANDIDATES, *TRADE_VOLUME_CANDIDATES)
CANDIDATE_BY_ID = {c.id: c for c in CANDIDATES}
