"""Source decisions every database must hold (rules 16, 38).

`uv run python -m app.cli source-decision --baseline` applies them. A pair already served by the
series named here is left alone, so running it twice changes nothing. When a pair has no decision
yet, its predecessor (the series that served it before) is recorded first, so it is retired and kept
for as-of reads before the change instead of being deleted.

Decisions made later are recorded with `source-decision` at the time; add one here only when every
database, including a fresh one, must hold it. Apply them first, then load the new series
(`ingest-eurostat`): a retired series gives up its canonical code (one live series per country and
indicator), which the new series takes.
"""

from dataclasses import dataclass
from datetime import date

from app.data.bis_ids import BATCH_A, BATCH_US, BIS_COUNTRY
from app.data.gap_ids import (
    BATCH_B_CORE,
    BATCH_B_IP,
    BATCH_C_CA,
    BATCH_C_GDP,
    BATCH_E_TRADE,
    BATCH_F_HPI,
    BATCH_J_BCI,
    BATCH_J_CCI,
    CHINA_FLOWS,
    FX_FLOWS,
    HICP_GEO,
    INDIA_FLOWS,
    OECD_FLOW_SERIES,
)
from app.data.indicator_concepts import _OECD_CONCEPT, BIS_CONCEPT
from app.data.macro_catalog import _OECD_BATCH_B, _OECD_ID, _OECD_ISO2
from app.data.macro_ids import ISO3_TO_ISO2

CONCEPT = "consumer_prices"
SWITCH_DATE = date(2026, 11, 19)
FIRST_DATE = date(1990, 1, 1)


@dataclass(frozen=True)
class Predecessor:
    series_id: str
    source: str
    effective_from: date
    reason: str


@dataclass(frozen=True)
class BaselineDecision:
    country: str
    concept: str
    series_id: str
    source: str
    effective_from: date
    status: str
    reason: str
    predecessor: Predecessor | None = None
    # How the two series differ, when the numbers are not the same (rule 16, v3.18).
    difference: str = ""
    # The first period of an earlier source chosen under rule 38 whose history is shorter: periods
    # of the old series before it are given up, and stay in the retired series.
    starts: date | None = None


# The month the series serving each pair stopped at, at the 19 Nov 2026 probe. Eurostat had
# October 2026 for all of them (dataset updated 18 Nov 2026, 11:00 CET).
_LAST_BEFORE: dict[str, str] = {
    "AT": "2026-09", "BG": "2026-09", "CY": "2026-09", "CZ": "2026-09", "DE": "2026-09",
    "DK": "2026-09", "ES": "2026-09", "FI": "2026-09", "FR": "2026-09", "GR": "2026-09",
    "HR": "2026-09", "HU": "2026-09", "IE": "2026-09", "IS": "2026-08", "IT": "2026-09",
    "LT": "2026-09", "LV": "2026-09", "ME": "2026-09", "MK": "2026-08", "MT": "2026-08",
    "NL": "2026-09", "NO": "2026-09", "PL": "2026-09", "PT": "2026-09", "RO": "2026-08",
    "RS": "2026-09", "SE": "2026-09", "SK": "2026-09", "TR": "2026-09",
}  # fmt: skip
# Level with Eurostat at the probe: the IMF had October too. The tie goes to the more native
# source, Eurostat (rule 38, Part 0).
_TIED: frozenset[str] = frozenset({"AL", "BE", "CH", "EE", "LU", "SI"})
_ISO3 = {iso2: iso3 for iso3, iso2 in ISO3_TO_ISO2.items()}


def _predecessor(iso2: str) -> tuple[str, str, date] | None:
    """The series that served consumer prices before Eurostat: id, source, and from when."""
    if iso2 == "PT":
        return "CP0000PTM086NEST", "fred", date(2026, 11, 18)
    if iso2 in ("MT", "RS"):
        return f"BIS_CPI_{iso2}", "bis", FIRST_DATE
    if iso2 in _LAST_BEFORE or iso2 in _TIED:
        return f"IMF_CPI_{_ISO3[iso2]}", "imf", FIRST_DATE
    return None  # Kosovo: no series before


def _decision(iso2: str, geo: str) -> BaselineDecision:
    before = _predecessor(iso2)
    if before is None:
        reason = (
            "Eurostat serves the pair (rule 38, Bloc aggregator first): it is the only source that "
            "publishes Kosovo's HICP (October 2026 at the 19 Nov 2026 probe)."
        )
        return BaselineDecision(
            iso2, CONCEPT, f"ESTAT_HICP_{geo}", "eurostat", SWITCH_DATE, "confirmed", reason
        )
    old_id, old_source, old_from = before
    probe = (
        f"{old_id} ({old_source}) also held October 2026"
        if iso2 in _TIED
        else f"{old_id} ({old_source}) stopped at {_LAST_BEFORE[iso2]}"
    )
    reason = (
        "Eurostat serves the pair (rule 38, Bloc aggregator first): one definition for the bloc, "
        "whatever any other source's timing. First moved on 19 Nov 2026, when Eurostat held "
        f"October 2026 (dataset updated 18 Nov) and {probe}; provisional until v3.5 made it final. "
        "Eurostat's series may start later than the one it replaces; the earlier history stays "
        "in the retired series."
    )
    return BaselineDecision(
        iso2,
        CONCEPT,
        f"ESTAT_HICP_{geo}",
        "eurostat",
        SWITCH_DATE,
        "confirmed",
        reason,
        Predecessor(
            old_id,
            old_source,
            old_from,
            "Served the pair before the switch to Eurostat (rule 38, 19 Nov 2026).",
        ),
    )


# The United States' commercial property prices: a new pair, decided on 19 Nov 2026 (rule 38).
_US_COMMERCIAL_PROPERTY = BaselineDecision(
    "US",
    "commercial_property_prices",
    "BIS_CPP_US",
    "bis",
    SWITCH_DATE,
    "provisional",
    "BIS index (CoStar repeat sales since 1996, Federal Reserve Financial Accounts source) held "
    "Q2 2026 on 19 Nov 2026; FRED's COMREPUSQ159N (the IMF's financial soundness indicator, "
    "annual change) stopped at Q1 2026 and reached FRED in batches, the latest on 1 Oct 2026. "
    "The BIS is earlier at the same frequency. Provisional until a release cycle is measured "
    "(rule 38).",
)

BATCH_A_DATE = date(2026, 11, 22)
BATCH_US_DATE = date(2026, 12, 14)
BATCH_E_DATE = date(2026, 11, 25)
BATCH_F_DATE = date(2026, 11, 25)
BATCH_J_DATE = date(2026, 12, 3)
EURO_AREA_DATE = date(2026, 11, 29)


def _batch_a(code: str, area: str) -> BaselineDecision:
    return BaselineDecision(
        BIS_COUNTRY.get(area, area),
        BIS_CONCEPT[code],
        f"BIS_{code}_{area}",
        "bis",
        BATCH_A_DATE,
        "provisional",
        "A new pair: the BIS is the only candidate with a current feed (probe of 21 Nov 2026; "
        "latest period 2026-01 to 2026-10), so it serves from the start. Provisional until a "
        "release cycle is measured (rule 38).",
    )


def _batch_us(code: str, area: str) -> BaselineDecision:
    return BaselineDecision(
        BIS_COUNTRY.get(area, area),
        BIS_CONCEPT[code],
        f"BIS_{code}_{area}",
        "bis",
        BATCH_US_DATE,
        "provisional",
        "A new pair: no catalog series serves it and the BIS is the only registered candidate "
        "(staged 21 Nov 2026, full history loaded; coverage matrix of 14 Dec 2026). Provisional "
        "until a release cycle is measured (rule 38).",
    )


def _batch_b_eurostat(concept: str, series_id: str, country: str, month: str) -> BaselineDecision:
    return BaselineDecision(
        country,
        concept,
        series_id,
        "eurostat",
        BATCH_A_DATE,
        "confirmed",
        f"Bloc aggregator first (rule 38): Eurostat serves the pair whenever it publishes it; "
        f"its latest month was {month} on 22 Nov 2026.",
    )


def _batch_b_oecd(concept: str, series_id: str, country: str) -> BaselineDecision:
    return BaselineDecision(
        country,
        concept,
        series_id,
        "oecd",
        BATCH_A_DATE,
        "provisional",
        "A new pair: the OECD is the only candidate with a current feed (probe of 21 Nov 2026; "
        "latest month 2026-09 or 2026-10), so it serves from the start. Provisional until a "
        "release cycle is measured (rule 38).",
    )


def _batch_c_eurostat(concept: str, series_id: str, country: str) -> BaselineDecision:
    return BaselineDecision(
        country,
        concept,
        series_id,
        "eurostat",
        BATCH_A_DATE,
        "confirmed",
        "Bloc aggregator first (rule 38): Eurostat serves the pair whenever it publishes it; "
        "the series was current when staged and loaded on 22 Nov 2026, and the release check "
        "keeps watching it.",
    )


def _batch_e_eurostat_trade(geo: str, country: str) -> BaselineDecision:
    return BaselineDecision(
        country,
        "merchandise_trade_balance",
        f"ESTAT_TRADE_{geo}",
        "eurostat",
        BATCH_E_DATE,
        "confirmed",
        "Bloc aggregator first (rule 38): Eurostat is the priority source for this EU pair. "
        "The owner accepted commercial reuse with attribution on 25 Nov 2026; serving remains "
        "subject to the reviewed eligibility PR.",
    )


def _batch_j_survey(concept: str, series_id: str, country: str) -> BaselineDecision:
    return BaselineDecision(
        country,
        concept,
        series_id,
        "eurostat",
        BATCH_J_DATE,
        "confirmed",
        "Bloc aggregator first (rule 38): Eurostat distributes the European Commission's survey "
        "for this pair and no other source holds it. Staged, loaded over its full history and "
        "current to November 2026 (3 Dec 2026); DG ECFIN licence CC BY 4.0 (rule 7).",
    )


def _batch_f_eurostat_hpi(geo: str, country: str) -> BaselineDecision:
    return BaselineDecision(
        country,
        "residential_property_prices",
        f"ESTAT_HPI_{geo}",
        "eurostat",
        BATCH_F_DATE,
        "confirmed",
        "Bloc aggregator first (rule 38): Eurostat is the priority source for this residential "
        "HPI pair. The owner accepted commercial reuse with attribution on 25 Nov 2026.",
    )


_EURO_AREA_UNEMPLOYMENT = BaselineDecision(
    "EA",
    "unemployment_rate",
    "ESTAT_UNE_EA21",
    "eurostat",
    EURO_AREA_DATE,
    "confirmed",
    "Bloc aggregator first (rule 38): Eurostat is the priority source for this Euro Area pair. "
    "The EA21 monthly series is current through September 2026; the owner accepted commercial "
    "reuse with attribution on 29 Nov 2026.",
)
_EURO_AREA_GDP = BaselineDecision(
    "EA",
    "real_gdp",
    "ESTAT_GDP_EA21",
    "eurostat",
    EURO_AREA_DATE,
    "confirmed",
    "Bloc aggregator first (rule 38): Eurostat is the priority source for this Euro Area pair. "
    "The EA21 quarterly series is current through 2026 Q3; the owner accepted commercial reuse "
    "with attribution on 29 Nov 2026.",
    Predecessor(
        "OECD_GDP_EA",
        "oecd",
        BATCH_A_DATE,
        "Served Euro Area real GDP before the source change to Eurostat on 29 Nov 2026.",
    ),
)


def _batch_d_oecd(concept: str, series_id: str, country: str) -> BaselineDecision:
    return BaselineDecision(
        country,
        concept,
        series_id,
        "oecd",
        BATCH_A_DATE,
        "provisional",
        "A new pair: the OECD is the only candidate with a current feed (probe of 21 Nov 2026), "
        "so it serves from the start. Provisional until a release cycle is measured (rule 38).",
    )


EA_ANALOGUE_DATE = date(2026, 12, 2)
_EA_ANALOGUES = (
    ("ESTAT_EA_EMP", "employment"),
    ("ESTAT_EA_RETAIL", "retail_trade_volume"),
    ("ESTAT_EA_HHCONS", "real_consumer_spending"),
    ("ESTAT_EA_SERV", "services_prices"),
    ("ESTAT_EA_CCI", "consumer_sentiment"),
    ("ESTAT_EA_ICI", "business_confidence"),
)


def _ea_analogue(series_id: str, concept: str) -> BaselineDecision:
    return BaselineDecision(
        "EA",
        concept,
        series_id,
        "eurostat",
        EA_ANALOGUE_DATE,
        "confirmed",
        "Bloc aggregator first (rule 38): Eurostat serves the euro area wherever it publishes the "
        "indicator. Staged, loaded over its full history and approved by the owner on 2 Dec 2026 "
        "as the euro-area analogue of a US scorecard indicator.",
    )


EA_PPI_DATE = date(2026, 12, 25)
# The domestic series first: it takes the pair from the total, which then serves its own.
_EA_PPI = (
    BaselineDecision(
        "EA",
        "industrial_producer_prices",
        "ESTAT_PPI_EA21",
        "eurostat",
        EA_PPI_DATE,
        "confirmed",
        "Domestic market, the measure held for the member countries. Until this date the pair was "
        "served by the total (ESTAT_EA_PPI), mislabelled domestic. Owner, 25 Dec 2026.",
    ),
    BaselineDecision(
        "EA",
        "total_producer_prices",
        "ESTAT_EA_PPI",
        "eurostat",
        EA_PPI_DATE,
        "confirmed",
        "Home and export sales together: another measure than the domestic series, kept beside it "
        "(rule 16). Owner, 25 Dec 2026.",
    ),
)
ECB_YIELDS_DATE = date(2026, 12, 2)
_ECB_NEW = (
    ("YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y", "yield_2y"),
    ("YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y", "yield_10y"),
    ("YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_3M", "yield_3m"),
    ("CISS.D.U2.Z0Z.4F.EC.SS_CIN.IDX", "financial_stress"),
)


def _ecb_new(series_id: str, concept: str) -> BaselineDecision:
    return BaselineDecision(
        "EA",
        concept,
        series_id,
        "ecb",
        ECB_YIELDS_DATE,
        "provisional",
        "A new pair: the ECB is the only candidate with a current feed (probe of 30 Nov 2026), so "
        "it serves from the start. Provisional until a release cycle is measured (rule 38). The "
        "owner chose the ECB's AAA curve over Germany's 2-year yield on 2 Dec 2026.",
    )


_NEW_PAIR_FLOWS = frozenset(
    {"OECD_CA_CAN", "OECD_CA_AUS", "OECD_CA_COL"}
    | {s.id for s in (*INDIA_FLOWS, *CHINA_FLOWS, *FX_FLOWS)}
    # 29 Dec 2026, also held by no source before.
    | {f"OECD_IR3_{a}" for a in ("JPN", "NOR", "DNK", "KOR", "MEX", "ZAF")}
    | {f"OECD_ULC_{a}" for a in ("JPN", "AUS")}
    | {"OECD_STARTS_JPN", "OECD_SERVICES_KOR"}
)  # 12 Dec 2026: held by no source

BASELINE: tuple[BaselineDecision, ...] = (
    *(_decision(i, g) for i, g in HICP_GEO.items()),
    _US_COMMERCIAL_PROPERTY,
    *(_batch_a(code, area) for code, areas in BATCH_A.items() for area in areas),
    *(_batch_us(code, area) for code, areas in BATCH_US.items() for area in areas),
    *(
        _batch_b_eurostat("core_consumer_prices", f"ESTAT_CORE_{g}", i, "2026-10")
        for g, i in BATCH_B_CORE.items()
    ),
    *(
        _batch_b_eurostat("industrial_production", f"ESTAT_IP_{g}", i, "2026-09")
        for g, i in BATCH_B_IP.items()
    ),
    *(
        _batch_b_oecd(_OECD_CONCEPT[m], f"OECD_{_OECD_ID[m]}_{a}", _OECD_ISO2[a])
        for m, areas in _OECD_BATCH_B.items()
        for a in areas
    ),
    *(_batch_c_eurostat("real_gdp", f"ESTAT_GDP_{g}", g) for g in BATCH_C_GDP),
    *(_batch_c_eurostat("current_account_to_gdp", f"ESTAT_CA_{g}", g) for g in BATCH_C_CA),
    *(_batch_e_eurostat_trade(geo, country) for geo, country in BATCH_E_TRADE.items()),
    *(_batch_f_eurostat_hpi(geo, country) for geo, country in BATCH_F_HPI.items()),
    *(_batch_j_survey("business_confidence", f"ESTAT_BCI_{g}", c) for g, c in BATCH_J_BCI.items()),
    *(_batch_j_survey("consumer_sentiment", f"ESTAT_CCI_{g}", c) for g, c in BATCH_J_CCI.items()),
    _EURO_AREA_UNEMPLOYMENT,
    _EURO_AREA_GDP,
    *_EA_PPI,
    # The balance-of-payments series (OECD_BOP_) are new pairs with no earlier source to compare.
    *(
        _batch_d_oecd(s.concept, s.id, s.country)
        for s in OECD_FLOW_SERIES
        if not s.id.startswith("OECD_BOP_") and s.id not in _NEW_PAIR_FLOWS
    ),
    *(_ea_analogue(sid, concept) for sid, concept in _EA_ANALOGUES),
    *(_ecb_new(sid, concept) for sid, concept in _ECB_NEW),
    BaselineDecision(
        "SG",
        CONCEPT,
        "SINGSTAT_CPI",
        "singstat",
        date(2026, 12, 24),
        "confirmed",
        "Original producer first (rule 38); the owner agreed on 24 Dec 2026 to retire the IMF "
        "copy. Not identical: the IMF's 12-month rate equals that of SingStat's unadjusted index; "
        "the index stored is seasonally adjusted (rule 29) and differs by 0.09 points on average, "
        "0.76 at most. SingStat starts 1961 and held November 2026; the IMF copy started 2006 and "
        "held September 2026.",
        Predecessor(
            "IMF_CPI_SGP",
            "imf",
            FIRST_DATE,
            "The IMF served the pair from its first load; recorded when it was replaced.",
        ),
        difference="Same measure, all items; the IMF rate is of the unadjusted index, the index "
        "stored is seasonally adjusted (0.09 points on average, 0.76 at most).",
    ),
    BaselineDecision(
        "MD",
        CONCEPT,
        "STATMD_CPI",
        "statmd",
        date(2027, 1, 1),
        "confirmed",
        "Original producer first (rule 38): the National Bureau of Statistics published November "
        "2026 when the IMF copy stopped at July 2026. 1992 to 1994 are the IMF's, 1995 to 1999 "
        "are worked out from the Bureau's index, 2000 on is the Bureau's published rate.",
        Predecessor(
            "IMF_CPI_MDA",
            "imf",
            FIRST_DATE,
            "The IMF served the pair from its first load; recorded when it was replaced.",
        ),
        difference="Same measure, all items, 12-month rate. The Bureau publishes one decimal. "
        "Over 319 shared months from 2000 the two differ by 0.06 points on average and 0.47 at "
        "most, in August 2003.",
    ),
    BaselineDecision(
        "NG",
        CONCEPT,
        "CBN_CPI",
        "cbn",
        date(2027, 1, 1),
        "confirmed",
        "National source first (rule 38): the Central Bank of Nigeria's table of the statistics "
        "bureau's headline rate held November 2026 when the IMF copy stopped at August 2026.",
        Predecessor(
            "IMF_CPI_NGA",
            "imf",
            FIRST_DATE,
            "The IMF served the pair from its first load; recorded when it was replaced.",
        ),
        difference="Same measure, headline rate, all items. 247 of 248 shared months agree to "
        "the Bank's one decimal. In June 2025 the Bank shows 26.06, its May figure again, and "
        "the IMF 25.29.",
    ),
    BaselineDecision(
        "HK",
        CONCEPT,
        "CSD_CPI",
        "censtatd",
        date(2026, 12, 23),
        "confirmed",
        "Original producer first (rule 38): the Census and Statistics Department's composite CPI "
        "runs from 1981 at the source and held November 2026; the IMF copy started October 2005 "
        "and held October 2026.",
        Predecessor(
            "IMF_CPI_HKG",
            "imf",
            FIRST_DATE,
            "The IMF served the pair from its first load. Deleted on 23 Dec 2026 against rule 16 "
            "and restored on 24 Dec 2026 from that day's backup, with its original load dates.",
        ),
        difference="Same measure, composite CPI, all items, unadjusted, 12-month rate. The IMF "
        "computes the rate itself; the Department publishes it to one decimal. Over 253 shared "
        "months they differ by 0.07 points on average and 0.75 at most, the most in 2009-10 "
        "and 2020.",
    ),
    BaselineDecision(
        "NZ",
        "real_gdp",
        "STATSNZ_REAL_GDP",
        "statsnz",
        date(2026, 12, 24),
        "confirmed",
        "Original producer first (rule 38), by the owner's rule of 24 Dec 2026: Stats NZ held "
        "2026 Q3 when the OECD copy held 2026 Q2, and its file starts in 1987 Q2.",
        Predecessor(
            "OECD_GDP_NZL",
            "oecd",
            date(2026, 11, 22),
            "A new pair on 22 Nov 2026: the OECD was the only source probed (batch D).",
        ),
        difference="Same measure, expenditure-based GDP, chain volume, seasonally adjusted, New "
        "Zealand dollars. Stats NZ has revised its figures since the OECD's copy: over 146 shared "
        "quarters the level differs by 0.10% on average and 0.98% at most, the latest quarters "
        "most.",
    ),
    BaselineDecision(
        "SG",
        "residential_property_prices",
        "SINGSTAT_HOME_PRICES",
        "singstat",
        date(2026, 12, 24),
        "confirmed",
        "Owner's decision, 24 Dec 2026: the Urban Redevelopment Authority's own index replaces the "
        "BIS copy of it. Same index: the BIS value is the Authority's times 0.75259 in all 114 "
        "shared quarters. The Authority's starts 1975 and holds 2026 Q3; the BIS starts 1998 and "
        "holds 2026 Q2.",
        Predecessor(
            "BIS_SPP_SG",
            "bis",
            FIRST_DATE,
            "The BIS served the pair from its first load; recorded when it was replaced.",
        ),
    ),
    BaselineDecision(
        "AU",
        "money_supply",
        "RBA_M3_SA",
        "rba",
        date(2026, 12, 31),
        "confirmed",
        "The adjusted version of the same Reserve Bank table (rule 29, national source): it "
        "holds every month from 1990 to November 2026.",
        Predecessor(
            "RBA_M3",
            "rba",
            FIRST_DATE,
            "Served the pair from its first load, not seasonally adjusted.",
        ),
        difference="Same measure, seasonally adjusted instead of not. Over 442 shared "
        "months the level "
        "differs by 0.32% on average and 1.34% at most, yearly growth by 0.08 points on average "
        "and 0.40 at most.",
    ),
    BaselineDecision(
        "JP",
        "money_supply",
        "BOJ_M3_SA",
        "boj",
        date(2026, 12, 31),
        "confirmed",
        "Original producer first (rule 38) and its adjusted version (rule 29): the Bank of "
        "Japan and the OECD both held October 2026. The Bank's adjusted M3 starts in April "
        "2003; the OECD's adjusted copy fills 1990 to March 2003 (rule 40).",
        Predecessor(
            "OECD_M3_JPN",
            "oecd",
            date(2026, 12, 26),
            "Served the pair from its first load, not seasonally adjusted.",
        ),
        difference="Same measure, seasonally adjusted instead of not. In the same unit, "
        "over 442 shared "
        "months the level differs by 0.31% on average and 1.69% at most, yearly growth by 0.12 "
        "points on average and 1.33 at most.",
    ),
    BaselineDecision(
        "NO",
        "money_supply",
        "SSB_M3_SA",
        "ssb",
        date(2026, 12, 31),
        "confirmed",
        "Original producer first (rule 38): Statistics Norway held November 2026, the OECD "
        "October, and it is adjusted (rule 29). No adjusted figure starts before December 1992; "
        "the owner accepted the later start on 31 Dec 2026.",
        Predecessor(
            "OECD_M3_NOR",
            "oecd",
            date(2026, 12, 26),
            "Served the pair from its first load, not seasonally adjusted.",
        ),
        difference="Seasonally adjusted instead of not, and its months before 2008 are an "
        "older M2 times "
        "0.942819, which the OECD calls M3 and leaves unjoined. From 2008 the level differs by "
        "0.71% on average and 2.28% at most; yearly growth, 2008 left out, by 0.12 points on "
        "average and 0.92 at most.",
        starts=date(1992, 12, 1),
    ),
    BaselineDecision(
        "KR",
        "money_supply",
        "OECD_M3_SA_KOR",
        "oecd",
        date(2026, 12, 31),
        "confirmed",
        "The adjusted version of the same OECD series (rules 16 and 29), the owner's decision "
        "of 31 Dec 2026. The Bank of Korea gives keys to residents only.",
        Predecessor(
            "OECD_M3_KOR",
            "oecd",
            date(2026, 12, 26),
            "Served the pair from its first load, not seasonally adjusted.",
        ),
        difference="Same measure, seasonally adjusted instead of not. Over 275 shared "
        "months the level "
        "differs by 0.25% on average and 0.96% at most, yearly growth by 0.20 points on average "
        "and 0.74 at most.",
    ),
)

# Series kept although they are no longer in the catalog: the pair's history stays readable as of
# dates before the switch (rule 16). The doctor and the pruning never delete them.
PREDECESSORS: frozenset[str] = frozenset(
    b.predecessor.series_id for b in BASELINE if b.predecessor is not None
)
