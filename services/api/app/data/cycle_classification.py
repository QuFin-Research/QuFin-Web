"""Business-cycle timing for series that are not Conference Board index components.

Every catalog series has a cycle: leading (turns before the economy), coincident (moves with it)
or lagging (confirms after). The Conference Board classifies its own index components; they are
tagged in app/data/macro_catalog.py. Everything else is QuFin's classification from standard
analyst practice, with the reason below. It is judgement, not a published standard: a series
may be argued either way, so change it here (one place) with the reason, never silently.
A series without a cycle fails to load (macro_catalog.py), so a new series cannot skip this.
"""

from typing import Literal

from app.data.ar_ids import AR_SERIES
from app.data.au_ids import ABS_SERIES, RBA_SERIES
from app.data.banxico_ids import BANXICO_SERIES
from app.data.bea_ids import BEA_SERIES
from app.data.bis_ids import BIS_SERIES, MEASURES
from app.data.boc_ids import BOC_SERIES
from app.data.boe_ids import BOE_SERIES
from app.data.boj_ids import BOJ_SERIES
from app.data.cb_yield_ids import CB_YIELDS
from app.data.census_ids import CENSUS_SERIES
from app.data.commodity_ids import ENERGY_SERIES, PRICE_SERIES
from app.data.ecb_bop_ids import ECB_BOP
from app.data.ecb_country_ids import ECB_COUNTRY_SERIES
from app.data.ecb_reserves_ids import ECB_RESERVES_XGOLD
from app.data.estat_ids import ESTAT_SERIES
from app.data.fso_ids import FSO_SERIES
from app.data.fx_ids import FX_RATES
from app.data.gap_ids import (
    BCB_SERIES,
    EUROSTAT_SERIES,
    FRED_ADDITIONS,
    OECD_FLOW_SERIES,
    ONS_SERIES,
)
from app.data.hk_ids import HK_SERIES
from app.data.imf_flow_ids import IMF_FLOW_SERIES
from app.data.inegi_ids import INEGI_SERIES
from app.data.macro_ids import IMF_CPI, OECD_MACRO
from app.data.mlit_ids import MLIT_SERIES
from app.data.mof_ids import MOF_SERIES
from app.data.my_ids import MY_SERIES
from app.data.national_cpi_ids import NATIONAL_CPI
from app.data.nbs_ids import NBS_SERIES
from app.data.nz_ids import NZ_SERIES
from app.data.reserves_ids import RESERVES
from app.data.se_ids import SE_SERIES
from app.data.sg_ids import SG_SERIES
from app.data.snb_ids import SNB_SERIES
from app.data.statcan_ids import STATCAN_SERIES
from app.data.trade_volume_ids import TRADE_VOLUMES
from app.data.ua_ids import UA_SERIES
from app.data.worldbank_ids import WB_SERIES
from app.data.wto_ids import WTO_SERIES

Cycle = Literal["leading", "coincident", "lagging"]

_MARKET = "Market prices discount the future, so they turn before activity."
_COMMODITY = "Commodity prices respond to expected demand and turn before activity."
_FISCAL = "Fiscal balances and debt follow the cycle (automatic stabilisers)."
_INVENTORY = "Inventories build or draw after demand has already changed."
_FLOW = "Trade flows reflect current demand and prices."
_PRODUCT = "Product supplied is consumption: it moves with activity."
_INFLATION = "Inflation follows the cycle; it confirms rather than predicts."

QUFIN_CYCLE: dict[str, tuple[Cycle, str]] = {
    # --- Prices -----------------------------------------------------------------------------
    "PCEPILFE": ("lagging", _INFLATION),
    "PPIFIS": ("coincident", "Producer prices move with industrial activity and input costs."),
    "CE16OV": ("coincident", "Employment moves with output as firms hire and shed workers."),
    "PPIIDC": ("coincident", "Factory prices follow input costs and demand as the cycle runs."),
    "GASREGW": ("coincident", "Retail fuel prices move with crude oil and current demand."),
    "HICP.M.U2.N.000000.4D0.ANR": ("lagging", _INFLATION),
    "HICP.M.U2.N.XEF000.4D0.ANR": ("lagging", _INFLATION),
    "T10YIE": ("leading", "Market inflation expectations move before realised inflation."),
    # --- Rates, credit and money --------------------------------------------------------------
    "DGS2": ("leading", "The 2-year yield prices the expected policy path ahead of the data."),
    "DFII10": ("leading", "Real yields move first on growth and policy expectations."),
    "BAA10Y": ("leading", "Credit spreads widen before downturns."),
    "FEDFUNDS": ("lagging", "Central banks set rates in response to the economy."),
    "FM.D.U2.EUR.4F.KR.DFR.LEV": ("lagging", "Central banks set rates in response to the economy."),
    "YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y": (
        "leading",
        "The 2-year yield prices the expected policy path ahead of the data.",
    ),
    "YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y": (
        "leading",
        "Long yields price growth and inflation expectations early.",
    ),
    "YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_3M": (
        "leading",
        "The 3-month yield prices the next policy decisions.",
    ),
    "CISS.D.U2.Z0Z.4F.EC.SS_CIN.IDX": (
        "leading",
        "Financial stress builds before activity weakens.",
    ),
    "WALCL": ("lagging", "The central bank changes its balance sheet in response to conditions."),
    "M2SL": ("leading", "Money growth tends to lead activity."),
    "BSI.M.U2.Y.V.M30.X.1.U2.2300.Z01.E": ("leading", "Money growth tends to lead activity."),
    "BSI.M.U2.Y.U.A20.A.1.U2.2240.Z01.E": (
        "lagging",
        "Bank loans to companies keep growing late into an upturn.",
    ),
    "RESC.Q.I9._T.N._TC.TVAL.4F0.TH.N.IX": (
        "lagging",
        "Property values adjust after rents and borrowing costs have moved.",
    ),
    "BSI.M.U2.Y.U.A21.A.1.U2.2250.Z01.E": (
        "coincident",
        "Households borrow to spend as the cycle runs.",
    ),
    "CP": ("leading", "Corporate profits turn down before recessions."),
    # --- Currencies ---------------------------------------------------------------------------
    "DEXUSEU": ("leading", _MARKET),
    "DEXUSUK": ("leading", _MARKET),
    "DEXJPUS": ("leading", _MARKET),
    "DEXUSAL": ("leading", _MARKET),
    "DEXUSNZ": ("leading", _MARKET),
    "DEXCAUS": ("leading", _MARKET),
    "DEXSZUS": ("leading", _MARKET),
    "DTWEXBGS": ("leading", _MARKET),
    # --- Commodity prices ---------------------------------------------------------------------
    "DCOILWTICO": ("leading", _COMMODITY),
    "DCOILBRENTEU": ("leading", _COMMODITY),
    "DHHNGSP": ("leading", _COMMODITY),
    # --- External and fiscal ------------------------------------------------------------------
    "BOPGSTB": ("lagging", "Trade balances adjust after the cycle has turned."),
    **{
        series_id: (
            "coincident",
            "Reserves move with current balance-of-payments flows and central bank intervention.",
        )
        for series_id in RESERVES
    },
    "MTSDS133FMS": ("lagging", _FISCAL),
    "GFDEGDQ188S": ("lagging", _FISCAL),
    "TREAS_DEBT_TOTAL": ("lagging", _FISCAL),
    "TREAS_AVG_RATE_MARKETABLE": ("lagging", _FISCAL),
    "TREAS_INTEREST_EXPENSE": ("lagging", _FISCAL),
    "TREAS_RESERVES_XGOLD": (
        "coincident",
        "Reserves move with current balance-of-payments flows and official intervention.",
    ),
    # --- Energy (EIA weekly petroleum) ----------------------------------------------------------
    "WCESTUS1": ("lagging", _INVENTORY),
    "W_EPC0_SAX_YCUOK_MBBL": ("lagging", _INVENTORY),
    "WGTSTUS1": ("lagging", _INVENTORY),
    "WDISTUS1": ("lagging", _INVENTORY),
    "WCSSTUS1": ("lagging", "Government reserve stocks change by policy decision, after events."),
    "WCRFPUS2": ("lagging", "Production responds to prices with a lag."),
    "WPULEUS3": ("coincident", "Refinery runs track current demand for fuel."),
    "WCRIMUS2": ("coincident", _FLOW),
    "WCREXUS2": ("coincident", _FLOW),
    "WRPUPUS2": ("coincident", _PRODUCT),
    "WGFUPUS2": ("coincident", _PRODUCT),
    "WDIUPUS2": ("coincident", _PRODUCT),
    # --- BLS (P1-12) ----------------------------------------------------------------------------
    "ECIALLCIV": ("lagging", "Wages and benefits follow price inflation with a lag."),
    # --- BIS (P1-22) --------------------------------------------------------------------------
    **{
        series_id: (MEASURES[code].cycle, MEASURES[code].cycle_reason)
        for series_id, (code, _area) in BIS_SERIES.items()
    },
    # --- Coverage gaps (Sprints 1-4) ---------------------------------------------------------
    **{a.id: (a.cycle, a.cycle_reason) for a in FRED_ADDITIONS},
    **{s.id: (s.cycle, s.cycle_reason) for s in ONS_SERIES},
    **{s.id: (s.cycle, s.cycle_reason) for s in BOE_SERIES},
    **{s.id: (s.cycle, s.cycle_reason) for s in ECB_BOP},
    **{s.id: (s.cycle, s.cycle_reason) for s in ECB_COUNTRY_SERIES},
    **{s.id: (s.cycle, s.cycle_reason) for s in MOF_SERIES},
    **{s.id: (s.cycle, s.cycle_reason) for s in BOJ_SERIES},
    **{s.id: (s.cycle, s.cycle_reason) for s in BANXICO_SERIES},
    **{s.id: (s.cycle, s.cycle_reason) for s in TRADE_VOLUMES},
    **{s.id: (s.cycle, s.cycle_reason) for s in INEGI_SERIES},
    **{s.id: (s.cycle, s.cycle_reason) for s in ESTAT_SERIES},
    **{s.id: (s.cycle, s.cycle_reason) for s in MLIT_SERIES},
    **{s.id: (s.cycle, s.cycle_reason) for s in STATCAN_SERIES},
    **{s.id: (s.cycle, s.cycle_reason) for s in FSO_SERIES},
    **{s.id: (s.cycle, s.cycle_reason) for s in SNB_SERIES},
    **{s.id: (s.cycle, s.cycle_reason) for s in CB_YIELDS},
    **{s.id: (s.cycle, s.cycle_reason) for s in NBS_SERIES},
    **{s.id: (s.cycle, s.cycle_reason) for s in ENERGY_SERIES},
    **{s.id: ("leading", _COMMODITY) for s in PRICE_SERIES},
    **{f.id: ("leading", _MARKET) for f in FX_RATES},
    **{s.id: (s.cycle, s.cycle_reason) for s in HK_SERIES},
    **{s.id: (s.cycle, s.cycle_reason) for s in SG_SERIES},
    **{p.id: (p.cycle, p.cycle_reason) for p in IMF_FLOW_SERIES},
    **{n.id: (n.cycle, n.cycle_reason) for n in NZ_SERIES},
    **{u.id: ("leading", "Firms' expectations turn before their output does.") for u in UA_SERIES},
    **{
        a.id: ("coincident", "Output is the cycle itself: real GDP moves with it.")
        for a in AR_SERIES
    },
    **{m.id: (m.cycle, m.cycle_reason) for m in MY_SERIES},
    **{w.id: (w.cycle, w.cycle_reason) for w in SE_SERIES},
    **{s.id: (s.cycle, s.cycle_reason) for s in BOC_SERIES},
    **{s.id: (s.cycle, s.cycle_reason) for s in ABS_SERIES},
    **{s.id: (s.cycle, s.cycle_reason) for s in RBA_SERIES},
    ECB_RESERVES_XGOLD.id: (
        "coincident",
        "Reserves move with current balance-of-payments flows and central bank intervention.",
    ),
    **{s.id: (s.cycle, s.cycle_reason) for s in BEA_SERIES},
    **{s.id: (s.cycle, s.cycle_reason) for s in CENSUS_SERIES},
    **{e.id: (e.cycle, e.cycle_reason) for e in EUROSTAT_SERIES},
    **{o.id: (o.cycle, o.cycle_reason) for o in OECD_FLOW_SERIES},
    **{w.id: (w.indicator.cycle, w.indicator.cycle_reason) for w in WB_SERIES},
    **{w.id: (w.indicator.cycle, w.indicator.cycle_reason) for w in WTO_SERIES},
    **{b.id: (b.cycle, b.cycle_reason) for b in BCB_SERIES},
    "SINGSTAT_UNE": ("lagging", "Employers hire and fire after output has already turned."),
    # --- Consumer prices and unemployment by country (P1-23) ---------------------------------
    **{series_id: ("lagging", _INFLATION) for series_id in IMF_CPI},
    **{c.id: ("lagging", _INFLATION) for c in NATIONAL_CPI},
    **{
        series_id: ("lagging", "Employers hire and fire after output has already turned.")
        for series_id in OECD_MACRO
    },
}
