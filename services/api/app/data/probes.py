"""What the discovery job asks each source (rule 34): one probe per source and indicator.

A probe says where an indicator would be found and how to ask for every economy at once (OECD:
one wildcard request) or one economy at a time (Eurostat: one series per request). The keys were
checked live on 21 Nov 2026. Probes read, they never store: the report says what each source
publishes, and a reviewed pull request decides what is staged or served (rules 26, 34 and 38).
Eurostat comes first for the economies it serves (rule 38, *Bloc aggregator first*).
"""

from dataclasses import dataclass, field
from typing import Literal

from app.data.bis_ids import MEASURES
from app.data.indicator_concepts import BIS_CONCEPT

Kind = Literal["oecd", "eurostat", "bis", "ecb"]


@dataclass(frozen=True)
class Probe:
    concept: str
    source: Kind
    note: str
    # OECD: the dataflow and a key with the area left open.
    flow: str = ""
    key: str = ""
    # Eurostat: the dataset and the filters (the economy is added to them).
    dataset: str = ""
    filters: dict[str, str] = field(default_factory=dict)
    # BIS: the dataflow is `flow`, the key has the economy left open, and these two say which
    # dimension names the economy and which version of the dataflow to ask.
    area_dimension: str = "REF_AREA"
    version: str = "1.0"
    months: int = 0  # a longer window than the default, for a quarterly indicator
    quarterly: bool = False  # Eurostat: a quarterly dataset (the window and periods differ)
    # Eurostat: the economies to ask (QuFin ISO2 -> Eurostat geo) instead of every economy it
    # serves, for an aggregate such as the euro area. ECB: the one economy the series is for.
    geos: dict[str, str] = field(default_factory=dict)


OECD_STES = "OECD.SDD.STES,DSD_STES@"
OECD_PRICES = "OECD.SDD.TPS,DSD_PRICES@DF_PRICES_ALL,"

OECD_CLI = "OECD.SDD.STES,DSD_STES@DF_CLI,"
_BIS_QUARTERLY_MONTHS = 18  # the latest quarter can sit more than 8 months back


def _k(*parts: str) -> str:
    """An SDMX key from its dimension values; an empty value leaves the dimension open."""
    return ".".join(parts)


# One wildcard request per BIS measure: the economy position of the key is left empty. The
# commercial property measure has a template of its own (`{part}`) and no wildcard, so it is not
# probed yet.
_BIS_PROBES = tuple(
    Probe(
        BIS_CONCEPT[m.code],
        "bis",
        m.title,
        flow=m.flow,
        key=m.key.replace("{areas}", ""),
        area_dimension=m.area_dimension,
        version=m.version,
        months=_BIS_QUARTERLY_MONTHS if m.frequency == "Quarterly" else 0,
    )
    for m in MEASURES.values()
    if "{areas}" in m.key and "{part}" not in m.key and m.code in BIS_CONCEPT
)

# Trade, the current account and real GDP (22 Nov 2026). The OECD publishes no monthly trade
# balance (exports and imports are separate series, so the balance would be derived, rule 16):
# the balances are the quarterly balance of payments, in US dollars. Eurostat's trade balance is
# monthly, seasonally adjusted, in euro.
_OECD_BOP = "OECD.SDD.TPS,DSD_BOP@DF_BOP,"
_OECD_QNA = "OECD.SDD.NAD,DSD_NAMAIN1@DF_QNA_EXPENDITURE_NATIO_CURR,"
_MACRO_FLOW_PROBES = (
    Probe(
        "real_gdp",
        "oecd",
        "Real GDP, chained volumes, national currency, seasonally adjusted, quarterly",
        flow=_OECD_QNA,
        key=_k("Q", "Y", "", "S1", "S1", "B1GQ", "", "", "", "XDC", "L", "N", ""),
        months=_BIS_QUARTERLY_MONTHS,
    ),
    Probe(
        "current_account_to_gdp",
        "oecd",
        "Current account balance, percent of GDP, quarterly",
        flow=_OECD_BOP,
        key=_k("", "WXD", "CA", "B", "T", "Q", "PT_B1GQ", ""),
        months=_BIS_QUARTERLY_MONTHS,
    ),
    Probe(
        "merchandise_trade_balance",
        "oecd",
        "Balance of goods, balance of payments basis, US dollars, quarterly",
        flow=_OECD_BOP,
        key=_k("", "WXD", "G", "B", "T", "Q", "USD_EXC", ""),
        months=_BIS_QUARTERLY_MONTHS,
    ),
    Probe(
        "trade_balance",
        "oecd",
        "Balance of goods and services, balance of payments basis, US dollars, quarterly",
        flow=_OECD_BOP,
        key=_k("", "WXD", "G_S", "B", "T", "Q", "USD_EXC", ""),
        months=_BIS_QUARTERLY_MONTHS,
    ),
    Probe(
        "real_gdp",
        "eurostat",
        "Real GDP, chain linked volumes (2020), national currency, seasonally adjusted",
        dataset="namq_10_gdp",
        filters={"freq": "Q", "unit": "CLV20_MNAC", "s_adj": "SCA", "na_item": "B1GQ"},
        months=_BIS_QUARTERLY_MONTHS,
        quarterly=True,
    ),
    Probe(
        "current_account_to_gdp",
        "eurostat",
        "Current account balance with the rest of the world, percent of GDP, quarterly",
        dataset="ei_bpm6ca_q",
        filters={
            "freq": "Q",
            "unit": "PC_GDP",
            "s_adj": "NSA",
            "sector10": "S1",
            "sectpart": "S1",
            "partner": "WRL_REST",
            "stk_flow": "BAL",
            "bop_item": "CA",
        },
        months=_BIS_QUARTERLY_MONTHS,
        quarterly=True,
    ),
    Probe(
        "residential_property_prices",
        "eurostat",
        "House price index, total purchases, 2015=100, quarterly",
        dataset="prc_hpi_q",
        filters={"freq": "Q", "purchase": "TOTAL", "unit": "I15_Q"},
        months=_BIS_QUARTERLY_MONTHS,
        quarterly=True,
    ),
    Probe(
        "merchandise_trade_balance",
        "eurostat",
        "Trade balance with the world, million euro, seasonally adjusted, monthly",
        dataset="ei_eteu27_2020_m",
        filters={
            "freq": "M",
            "stk_flow": "BAL_RT",
            "unit": "MIO-EUR-SA",
            "partner": "WORLD",
            "indic": "ET-T",
        },
    ),
)

# Eurostat's business and consumer surveys (the European Commission's harmonised surveys,
# `ei_bssi_m_r2`, monthly, seasonally adjusted balances), checked 30 Nov 2026: the industrial
# confidence indicator is the survey counterpart of the OECD's business confidence, and the
# consumer confidence indicator of its consumer confidence. The ECB publishes broad money only
# for the euro area as a whole (`BSI` with a country key returns none), so there is no probe
# for money supply.
_EC_SURVEYS = (
    Probe(
        "business_confidence",
        "eurostat",
        "Industrial confidence indicator, balance, seasonally adjusted",
        dataset="ei_bssi_m_r2",
        filters={"freq": "M", "indic": "BS-ICI-BAL", "s_adj": "SA"},
    ),
    Probe(
        "consumer_sentiment",
        "eurostat",
        "Consumer confidence indicator, balance, seasonally adjusted",
        dataset="ei_bssi_m_r2",
        filters={"freq": "M", "indic": "BS-CSMCI-BAL", "s_adj": "SA"},
    ),
)

# Euro-area analogues of the US scorecard's indicators (30 Nov 2026), asked for the euro area
# as a whole (Eurostat's `EA21`, the ECB's `U2`). The concept is the US indicator the series is the
# analogue of; whether it becomes the same concept is the design's equivalence table. Keys checked
# live: the ECB ones return current values; the Eurostat ones were read from each dataset's
# dimensions and are confirmed by this probe.
_EA = {"EA": "EA21"}
_EA_ANALOGUES = (
    Probe(
        "nonfarm_payrolls",
        "eurostat",
        "Total employment, domestic concept, thousand persons, seasonally adjusted",
        dataset="namq_10_pe",
        filters={"freq": "Q", "unit": "THS_PER", "s_adj": "SCA", "na_item": "EMP_DC"},
        months=_BIS_QUARTERLY_MONTHS,
        quarterly=True,
        geos=_EA,
    ),
    Probe(
        "job_openings",
        "eurostat",
        "Job vacancy rate, whole economy, seasonally adjusted",
        dataset="jvs_q_nace2",
        filters={
            "freq": "Q",
            "s_adj": "SA",
            "nace_r2": "B-S",
            "sizeclas": "TOTAL",
            "indic_em": "JVR",
        },
        months=_BIS_QUARTERLY_MONTHS,
        quarterly=True,
        geos=_EA,
    ),
    Probe(
        "retail_trade_volume",
        "eurostat",
        "Retail trade, volume of sales, seasonally and calendar adjusted, 2021=100",
        dataset="sts_trtu_m",
        filters={
            "freq": "M",
            "indic_bt": "VOL_SLS",
            "nace_r2": "G47",
            "s_adj": "SCA",
            "unit": "I21",
        },
        geos=_EA,
    ),
    Probe(
        "real_consumer_spending",
        "eurostat",
        "Household final consumption, chain linked volumes (2020), seasonally adjusted",
        dataset="namq_10_gdp",
        filters={"freq": "Q", "unit": "CLV20_MEUR", "s_adj": "SCA", "na_item": "P31_S14"},
        months=_BIS_QUARTERLY_MONTHS,
        quarterly=True,
        geos=_EA,
    ),
    Probe(
        "building_permits",
        "eurostat",
        "Building permits, residential buildings, number of dwellings, seasonally adjusted",
        dataset="sts_cobp_m",
        filters={
            "freq": "M",
            "indic_bt": "BPRM_DW",
            "cpa2_1": "CPA_F41001",
            "s_adj": "SCA",
            "unit": "I21",
        },
        geos=_EA,
    ),
    Probe(
        "producer_prices",
        "eurostat",
        "Producer prices in industry, domestic market, 2021=100",
        dataset="sts_inpp_m",
        filters={
            "freq": "M",
            "indic_bt": "PRC_PRR",
            "nace_r2": "B-E36",
            "s_adj": "NSA",
            "unit": "I21",
        },
        geos=_EA,
    ),
    Probe(
        "services_prices",
        "eurostat",
        "HICP services, annual rate of change",
        dataset="prc_hicp_minr",
        filters={"freq": "M", "unit": "RCH_A", "coicop18": "SERV"},
        geos=_EA,
    ),
    Probe(
        "consumer_sentiment",
        "eurostat",
        "Consumer confidence indicator, euro area, balance, seasonally adjusted",
        dataset="ei_bssi_m_r2",
        filters={"freq": "M", "indic": "BS-CSMCI-BAL", "s_adj": "SA"},
        geos=_EA,
    ),
    Probe(
        "manufacturing_new_orders_survey",
        "eurostat",
        "Industrial confidence indicator, euro area, balance, seasonally adjusted",
        dataset="ei_bssi_m_r2",
        filters={"freq": "M", "indic": "BS-ICI-BAL", "s_adj": "SA"},
        geos=_EA,
    ),
    Probe(
        "yield_2y",
        "ecb",
        "Euro-area government bond yield curve (AAA), spot rate, 2 years",
        flow="YC",
        key=_k("B", "U2", "EUR", "4F", "G_N_A", "SV_C_YM", "SR_2Y"),
        geos={"EA": "U2"},
    ),
    Probe(
        "yield_curve_10y_3m",
        "ecb",
        "10-year leg: euro-area government bond yield curve (AAA), spot rate, 10 years",
        flow="YC",
        key=_k("B", "U2", "EUR", "4F", "G_N_A", "SV_C_YM", "SR_10Y"),
        geos={"EA": "U2"},
    ),
    Probe(
        "yield_curve_10y_3m",
        "ecb",
        "3-month leg: euro-area government bond yield curve (AAA), spot rate, 3 months",
        flow="YC",
        key=_k("B", "U2", "EUR", "4F", "G_N_A", "SV_C_YM", "SR_3M"),
        geos={"EA": "U2"},
    ),
    Probe(
        "financial_stress",
        "ecb",
        "Composite indicator of systemic stress (CISS), euro area",
        flow="CISS",
        key=_k("D", "U2", "Z0Z", "4F", "EC", "SS_CIN", "IDX"),
        geos={"EA": "U2"},
    ),
)

PROBES: tuple[Probe, ...] = (
    *_BIS_PROBES,
    *_MACRO_FLOW_PROBES,
    *_EC_SURVEYS,
    *_EA_ANALOGUES,
    Probe(
        "leading_index",
        "oecd",
        "Composite leading indicator, amplitude adjusted",
        flow=OECD_CLI,
        key=".M.LI.IX..AA.IX..H",
    ),
    Probe(
        "business_confidence",
        "oecd",
        "Business confidence indicator, amplitude adjusted",
        flow=OECD_CLI,
        key=".M.BCICP.IX..AA.IX..H",
    ),
    Probe(
        "consumer_sentiment",
        "oecd",
        "Consumer confidence indicator, amplitude adjusted",
        flow=OECD_CLI,
        key=".M.CCICP.IX..AA.IX..H",
    ),
    Probe(
        "unemployment_rate",
        "oecd",
        "Unemployment rate, 15 years and over, monthly",
        flow="OECD.SDD.TPS,DSD_LFS@DF_IALFS_UNE_M,",
        key=".UNE_LF_M.PT_LF_SUB._Z.Y._T.Y_GE15._Z.M",
    ),
    Probe(
        "industrial_production",
        "eurostat",
        "Production in industry, seasonally and calendar adjusted, 2021=100",
        dataset="sts_inpr_m",
        filters={"freq": "M", "indic_bt": "PRD", "nace_r2": "B-D", "s_adj": "SCA", "unit": "I21"},
    ),
    Probe(
        "industrial_production",
        "oecd",
        "Production volume, industry excluding construction, seasonally adjusted",
        flow=f"{OECD_STES}DF_INDSERV,",
        key=".M.PRVM.IX.BTE.Y._Z._Z.N",
    ),
    Probe(
        "core_consumer_prices",
        "eurostat",
        "HICP excluding energy, food, alcohol and tobacco, annual rate",
        dataset="prc_hicp_minr",
        filters={"freq": "M", "unit": "RCH_A", "coicop18": "TOT_X_NRG_FOOD"},
    ),
    Probe(
        "core_consumer_prices",
        "oecd",
        "CPI excluding food and energy, index",
        flow=OECD_PRICES,
        key=".M.N.CPI.IX._TXCP01_NRG.N._Z",
    ),
    Probe(
        "money_supply",
        "oecd",
        "Broad money, national currency, seasonally adjusted",
        flow=f"{OECD_STES}DF_MONAGG,",
        key=".M.MABM.XDC._Z.Y._Z._Z.N",
    ),
)
