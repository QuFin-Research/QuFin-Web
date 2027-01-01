"""Read what a source offers for a series, before it is loaded and again later (rule 45).

The probe fetches the whole series from the source (no start date) and reports the first and last
non-empty period, the first period from 1990-01-01, and the periods missing in between. It stores
nothing. A source with no probe here cannot be used for a new series until one is added.
"""

from dataclasses import dataclass
from datetime import date

from app.connectors.abs_gfs import GfsClient
from app.connectors.banxico import BanxicoClient
from app.connectors.bcb import BcbClient
from app.connectors.bis import BisClient
from app.connectors.boc import BocClient
from app.connectors.boe_yields import BoeYieldClient
from app.connectors.boj import BojClient
from app.connectors.bundesbank import BundesbankClient
from app.connectors.cbn import CbnClient
from app.connectors.censtatd import CensTatdClient
from app.connectors.datagovmy import DataGovMyClient
from app.connectors.ecb import EcbClient
from app.connectors.eia import EiaClient
from app.connectors.eurostat import EurostatClient
from app.connectors.fred import FredClient
from app.connectors.fso import FsoClient
from app.connectors.hkma import HkmaClient
from app.connectors.imf import ImfClient
from app.connectors.indec import IndecClient
from app.connectors.inegi import InegiClient
from app.connectors.mof import MofClient
from app.connectors.nbs import NbsClient
from app.connectors.nbu import NbuClient
from app.connectors.oecd import CLI_FLOW, OecdClient
from app.connectors.ons import OnsClient
from app.connectors.pinksheet import PinkSheetClient
from app.connectors.rba_csv import RbaCsvClient
from app.connectors.riksbank import RiksbankClient
from app.connectors.scb import ScbClient
from app.connectors.singstat import SingStatClient
from app.connectors.snb import SnbClient
from app.connectors.statcan import StatcanClient
from app.connectors.statmd import StatmdClient
from app.connectors.statsnz import StatsNzClient
from app.connectors.wto import WtoClient
from app.data.ar_ids import AR_BY_ID
from app.data.au_ids import ABS_BY_ID, RBA_BY_ID
from app.data.banxico_ids import BANXICO_BY_ID
from app.data.bis_ids import BIS_SERIES, MEASURES
from app.data.boc_ids import BOC_BY_ID
from app.data.boe_ids import BOE_BY_ID
from app.data.boj_ids import BOJ_BY_ID
from app.data.cb_yield_ids import CB_YIELD_BY_ID
from app.data.commodity_ids import ENERGY_BY_ID, PRICE_BY_ID
from app.data.fso_ids import FSO_BY_ID
from app.data.fx_ids import FX_BY_ID
from app.data.gap_ids import (
    BCB_BY_ID,
    EUROSTAT_BY_ID,
    FRED_ADDITION_BY_ID,
    NOT_THE_PERIOD,
    OECD_FLOW_BY_ID,
    ONS_BY_ID,
)
from app.data.hk_ids import HK_BY_ID
from app.data.imf_flow_ids import IMF_FLOW_BY_ID
from app.data.inegi_ids import INEGI_BY_ID
from app.data.macro_catalog import OECD_SERIES
from app.data.mof_ids import MOF_BY_ID
from app.data.my_ids import MY_BY_ID
from app.data.national_cpi_ids import NATIONAL_CPI_BY_ID
from app.data.nbs_ids import NBS_BY_ID, NBS_RELEASES
from app.data.nz_ids import NZ_BY_ID
from app.data.se_ids import SE_BY_ID
from app.data.sg_ids import SG_BY_ID
from app.data.snb_ids import SNB_BY_ID
from app.data.statcan_ids import BOC_EARLIER, STATCAN_BY_ID
from app.data.trade_volume_ids import TRADE_VOLUME_BY_ID
from app.data.ua_ids import UA_BY_ID
from app.data.wto_ids import ECONOMIES, WTO_BY_ID
from app.domain.intake import DEFAULT_START, missing_periods
from app.jobs.ingest_au import gfs_observations
from app.jobs.ingest_boj import boj_observations
from app.jobs.ingest_eia import energy_observations
from app.jobs.ingest_eurostat import joined_series
from app.jobs.ingest_hk import hkma_observations, joined
from app.jobs.ingest_imf import flow_observations
from app.jobs.ingest_national import (
    brazil_observations,
    malaysian_observations,
    nz_observations,
    singapore_observations,
    swedish_observations,
)
from app.jobs.ingest_nbs import observations as nbs_observations
from app.jobs.ingest_oecd import indicator_key
from app.jobs.ingest_statcan import statcan_observations
from app.jobs.ingest_trade_volumes import CLIENTS, TradeClient, trade_observations
from app.jobs.ingest_worldbank import monthly_prices
from app.jobs.older_history import older_from_fred

PROBE_SOURCES = (
    "bis",
    "bcb",
    "boc",
    "boe",
    "bundesbank",
    "censtatd",
    "ecb",
    "eia",
    "eurostat",
    "fred",
    "hkma",
    "imf",
    "mof",
    "boj",
    "rba",
    "banxico",
    "boj_trade",
    "census_trade",
    "dosm",
    "ssb",
    "inegi",
    "abs",
    "nbs",
    "nbu",
    "statmd",
    "cbn",
    "indec",
    "datagovmy",
    "scb",
    "oecd",
    "ons",
    "riksbank",
    "singstat",
    "snb",
    "fso",
    "statcan",
    "statsnz",
    "worldbank",
    "wto",
)
type ProbeClient = (
    BisClient
    | BcbClient
    | BocClient
    | BoeYieldClient
    | BundesbankClient
    | CensTatdClient
    | EcbClient
    | EiaClient
    | EurostatClient
    | FredClient
    | HkmaClient
    | ImfClient
    | MofClient
    | NbsClient
    | NbuClient
    | IndecClient
    | DataGovMyClient
    | ScbClient
    | BojClient
    | RbaCsvClient
    | BanxicoClient
    | TradeClient
    | InegiClient
    | GfsClient
    | OecdClient
    | OnsClient
    | PinkSheetClient
    | RiksbankClient
    | SingStatClient
    | SnbClient
    | FsoClient
    | StatcanClient
    | StatsNzClient
    | WtoClient
)
_EARLIEST = date(1, 1, 1)


@dataclass(frozen=True)
class Offered:
    first: date
    first_in_scope: date
    last: date
    frequency: str
    missing: list[date]
    periods: list[date]


def summarise(observations: list[tuple[date, float]], frequency: str) -> Offered:
    periods = sorted(d for d, _ in observations)
    if not periods:
        raise ValueError("the source offers no values")
    in_scope = [d for d in periods if d >= DEFAULT_START] or periods
    return Offered(
        periods[0],
        in_scope[0],
        periods[-1],
        frequency,
        missing_periods(in_scope, frequency),
        in_scope,
    )


def source_of(series_id: str) -> str | None:
    if series_id in ENERGY_BY_ID:
        return "eia"
    if series_id in PRICE_BY_ID:
        return "worldbank"
    if series_id in WTO_BY_ID:
        return "wto"
    if series_id in HK_BY_ID:
        return HK_BY_ID[series_id].source
    if series_id in SNB_BY_ID:
        return "snb"
    if series_id in FSO_BY_ID:
        return "fso"
    if series_id in SG_BY_ID:
        return "singstat"
    if series_id in OECD_FLOW_BY_ID or series_id in OECD_SERIES:
        return "oecd"
    if series_id in ONS_BY_ID:
        return "ons"
    if series_id in NZ_BY_ID:
        return "statsnz"
    # A series joined from an older table needs that table too, which is not probed here.
    if series_id in BOC_BY_ID and series_id not in BOC_EARLIER:
        return "boc"
    if series_id in STATCAN_BY_ID:
        return "statcan"
    if series_id in BCB_BY_ID:
        return "bcb"
    if series_id in SE_BY_ID:
        return "scb"
    if series_id in MY_BY_ID:
        return "datagovmy"
    if series_id in UA_BY_ID:
        return "nbu"
    if series_id in NATIONAL_CPI_BY_ID:
        return NATIONAL_CPI_BY_ID[series_id].source
    if series_id in AR_BY_ID:
        return "indec"
    if series_id in IMF_FLOW_BY_ID:
        return "imf"
    if series_id in FRED_ADDITION_BY_ID or series_id in FX_BY_ID:
        return "fred"
    if series_id in NBS_BY_ID:
        return "nbs"
    if series_id in CB_YIELD_BY_ID:
        return CB_YIELD_BY_ID[series_id].source
    if series_id in BOE_BY_ID and BOE_BY_ID[series_id].months is not None:
        return "boe"
    if series_id in MOF_BY_ID and MOF_BY_ID[series_id].kind == "jgb":
        return "mof"
    if series_id in BOJ_BY_ID:
        return "boj"
    if series_id in RBA_BY_ID and not RBA_BY_ID[series_id].history:  # one current table
        return "rba"
    if series_id in BANXICO_BY_ID:
        return "banxico"
    if series_id in TRADE_VOLUME_BY_ID:
        return TRADE_VOLUME_BY_ID[series_id].source
    if series_id in INEGI_BY_ID:
        return "inegi"
    if series_id in ABS_BY_ID and ABS_BY_ID[series_id].gfs:  # the yearly finance workbooks
        return "abs"
    if series_id in EUROSTAT_BY_ID:
        return "eurostat"
    if series_id.startswith(
        ("BSI.", "RESC.", "CISS.", "CLIFS.")
    ):  # other ECB flows have no probe yet
        return "ecb"
    if series_id in BIS_SERIES:
        return "bis"
    return None


def probe(series_id: str, client: ProbeClient) -> Offered:
    if isinstance(client, EiaClient) and series_id in ENERGY_BY_ID:
        energy = ENERGY_BY_ID[series_id]
        return summarise(energy_observations(client, energy, None, date.today()), energy.frequency)
    if isinstance(client, PinkSheetClient) and series_id in PRICE_BY_ID:
        return summarise(monthly_prices(client, PRICE_BY_ID[series_id]), "Monthly")
    if isinstance(client, WtoClient) and series_id in WTO_BY_ID:
        wto = WTO_BY_ID[series_id]
        # Every economy in one request, which the client keeps for the next series (rule 28). The
        # WTO is asked for a range of years; its oldest table starts in 1948.
        reporters = [ECONOMIES[c][1] for c in wto.indicator.economies]
        by_economy = client.indicator(wto.indicator.code, reporters, date(1948, 1, 1))
        return summarise(by_economy[wto.reporter], wto.indicator.frequency)
    if isinstance(client, CensTatdClient) and series_id in HK_BY_ID:
        hk = HK_BY_ID[series_id]
        obs = client.series(hk.locator, hk.freq, hk.sv, hk.sv_desc, hk.extra, _EARLIEST)
        return summarise(joined(hk, obs, _EARLIEST), hk.frequency)
    if isinstance(client, HkmaClient) and series_id in HK_BY_ID:
        hk = HK_BY_ID[series_id]
        obs = hkma_observations(client, hk, _EARLIEST)
        return summarise(joined(hk, obs, _EARLIEST), hk.frequency)
    if isinstance(client, SnbClient) and series_id in SNB_BY_ID:
        sn = SNB_BY_ID[series_id]
        return summarise(client.series(sn.cube, sn.codes, _EARLIEST), sn.frequency)
    if isinstance(client, FsoClient) and series_id in FSO_BY_ID:
        fs = FSO_BY_ID[series_id]
        return summarise(client.series(fs.flow, fs.key, _EARLIEST), fs.frequency)
    if isinstance(client, SingStatClient) and series_id in SG_BY_ID:
        sg = SG_BY_ID[series_id]
        return summarise(singapore_observations(client, sg), sg.frequency)
    if isinstance(client, OecdClient) and series_id in OECD_FLOW_BY_ID:
        flow = OECD_FLOW_BY_ID[series_id]
        found = client.series(flow.flow, flow.key).observations
        wrong = NOT_THE_PERIOD.get(series_id, frozenset())
        obs = [(p, v) for p, v in found if v is not None and p not in wrong]
        return summarise(obs, flow.frequency)
    if isinstance(client, OecdClient) and series_id in OECD_SERIES:
        found = client.series(CLI_FLOW, indicator_key(series_id)).observations
        return summarise([(p, v) for p, v in found if v is not None], "Monthly")
    if isinstance(client, EcbClient) and series_id.startswith(("BSI.", "RESC.", "CISS.", "CLIFS.")):
        flow_id, key = series_id.split(".", 1)
        found = client.series(flow_id, key).observations
        return summarise(
            [(p, v) for p, v in found if v is not None],
            {"RESC": "Quarterly", "CISS": "Daily"}.get(flow_id, "Monthly"),
        )
    if isinstance(client, BcbClient) and series_id in BCB_BY_ID:
        monthly = brazil_observations(client, BCB_BY_ID[series_id], DEFAULT_START, date.today())
        return summarise(monthly, "Monthly")
    if isinstance(client, OnsClient) and series_id in ONS_BY_ID:
        uk = ONS_BY_ID[series_id]
        return summarise(list(client.series(uk.path, uk.frequency).observations), uk.frequency)
    if isinstance(client, ImfClient) and series_id in IMF_FLOW_BY_ID:
        imf = IMF_FLOW_BY_ID[series_id]
        obs = older_from_fred(series_id) + flow_observations(client, imf, None)
        return summarise(obs, imf.frequency)
    if isinstance(client, BocClient) and series_id in BOC_BY_ID:
        boc = BOC_BY_ID[series_id]
        return summarise(client.series(boc.code, date(1950, 1, 1)), boc.frequency)
    if isinstance(client, StatcanClient) and series_id in STATCAN_BY_ID:
        ca = STATCAN_BY_ID[series_id]
        obs = statcan_observations(client, ca, date(1900, 1, 1))
        return summarise(obs, ca.frequency)
    if isinstance(client, BanxicoClient) and series_id in BANXICO_BY_ID:
        mx = BANXICO_BY_ID[series_id]
        return summarise(client.series(mx.code, _EARLIEST, mx.year_to_date), mx.frequency)
    if isinstance(client, InegiClient) and series_id in INEGI_BY_ID:
        inegi = older_from_fred(series_id) + client.series(INEGI_BY_ID[series_id].code, _EARLIEST)
        return summarise(inegi, "Monthly")
    if isinstance(client, GfsClient) and series_id in ABS_BY_ID:
        yearly, _ = gfs_observations(client, ABS_BY_ID[series_id].gfs, date.today())
        return summarise(yearly, "Annual")
    if series_id in TRADE_VOLUME_BY_ID:
        volume = TRADE_VOLUME_BY_ID[series_id]
        if isinstance(client, CLIENTS[volume.source]):
            return summarise(trade_observations(client, volume, _EARLIEST), volume.frequency)
    if isinstance(client, BojClient) and series_id in BOJ_BY_ID:
        jp = BOJ_BY_ID[series_id]
        return summarise(boj_observations(client, jp, _EARLIEST), jp.frequency)
    if isinstance(client, RbaCsvClient) and series_id in RBA_BY_ID:
        au = RBA_BY_ID[series_id]
        held = client.table(au.table, {au.code})[au.code]
        if au.release:  # stored on the month's first day, as the loader does
            held = [(d.replace(day=1), v) for d, v in held]
        return summarise(held, au.frequency)
    if isinstance(client, ScbClient) and series_id in SE_BY_ID:
        se = SE_BY_ID[series_id]
        return summarise(swedish_observations(client, se, _EARLIEST), se.frequency)
    if isinstance(client, DataGovMyClient) and series_id in MY_BY_ID:
        my = MY_BY_ID[series_id]
        return summarise(malaysian_observations(client, my, _EARLIEST), my.frequency)
    if isinstance(client, IndecClient) and series_id in AR_BY_ID:
        return summarise(client.series(AR_BY_ID[series_id].code, _EARLIEST), "Quarterly")
    if isinstance(client, CbnClient) and series_id in NATIONAL_CPI_BY_ID:
        return summarise(client.headline_inflation(), "Monthly")
    if isinstance(client, StatmdClient) and series_id in NATIONAL_CPI_BY_ID:
        # The Bureau's own rate and, before 2000, the one worked out from its index.
        published = client.published_rate()
        earlier = [o for o in client.computed_rate() if o[0] < published[0][0]]
        return summarise(earlier + published, "Monthly")
    if isinstance(client, NbuClient) and series_id in UA_BY_ID:
        return summarise(client.series(UA_BY_ID[series_id].row, _EARLIEST), "Quarterly")
    if isinstance(client, StatsNzClient) and series_id in NZ_BY_ID:
        nz = NZ_BY_ID[series_id]
        obs = older_from_fred(series_id)
        obs += nz_observations(client, nz, None)
        return summarise(obs, nz.frequency)
    if isinstance(client, NbsClient) and series_id in NBS_BY_ID:
        kind = NBS_BY_ID[series_id].kind
        merged = dict(older_from_fred(series_id))
        merged |= dict(
            nbs_observations(kind, client.releases(kind, DEFAULT_START, NBS_RELEASES[kind]))
        )
        return summarise(sorted(merged.items()), "Monthly")
    if isinstance(client, RiksbankClient | BundesbankClient) and series_id in CB_YIELD_BY_ID:
        cb = CB_YIELD_BY_ID[series_id]
        # The Riksbank needs a range: its database starts after 1950.
        return summarise(client.series(cb.code, date(1950, 1, 1), date.today()), cb.frequency)
    if isinstance(client, BoeYieldClient) and series_id in BOE_BY_ID:
        months = BOE_BY_ID[series_id].months
        if months is not None:
            return summarise(client.nominal_spot(months, _EARLIEST), "Daily")
    if isinstance(client, MofClient) and series_id in MOF_BY_ID:
        return summarise(client.jgb_yield(MOF_BY_ID[series_id].column, _EARLIEST), "Daily")
    if isinstance(client, FredClient) and (
        series_id in FRED_ADDITION_BY_ID or series_id in FX_BY_ID
    ):
        # The newest vintage decides: a value the publisher has since withdrawn is not offered.
        newest = {v.period: v.value for v in client.vintages(series_id)}
        latest = {p: v for p, v in newest.items() if v is not None}
        frequency = client.series(series_id).frequency.split(",")[0]  # "Quarterly, End of Period"
        return summarise(sorted(latest.items()), frequency)
    if isinstance(client, EurostatClient) and series_id in EUROSTAT_BY_ID:
        eu = EUROSTAT_BY_ID[series_id]
        held = joined_series(client, eu, None)
        return summarise([(p, v) for p, v in held if v is not None], eu.frequency)
    if isinstance(client, BisClient) and series_id in BIS_SERIES:
        code, area = BIS_SERIES[series_id]
        measure = MEASURES[code]
        key = measure.key.format(areas=area, part=dict(measure.parts).get(area, ""))
        [series] = client.many(measure.flow, key, None, measure.version)
        obs = [(p, v) for p, v in series.observations if v is not None]
        return summarise(obs, measure.frequency)
    raise ValueError(f"no probe for {series_id} with this client")
