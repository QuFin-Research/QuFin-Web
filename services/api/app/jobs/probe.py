"""Read what a source offers for a series, before it is loaded and again later (rule 45).

The probe fetches the whole series from the source (no start date) and reports the first and last
non-empty period, the first period from 1990-01-01, and the periods missing in between. It stores
nothing. A source with no probe here cannot be used for a new series until one is added.
"""

from dataclasses import dataclass
from datetime import date

from app.connectors.censtatd import CensTatdClient
from app.connectors.hkma import HkmaClient
from app.connectors.singstat import SingStatClient
from app.connectors.snb import SnbClient
from app.data.hk_ids import HK_BY_ID
from app.data.sg_ids import SG_BY_ID
from app.data.snb_ids import SNB_BY_ID
from app.domain.intake import DEFAULT_START, missing_periods
from app.jobs.ingest_national import singapore_observations

PROBE_SOURCES = ("censtatd", "hkma", "singstat", "snb")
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
    if series_id in HK_BY_ID:
        return HK_BY_ID[series_id].source
    if series_id in SNB_BY_ID:
        return "snb"
    if series_id in SG_BY_ID:
        return "singstat"
    return None


def probe(
    series_id: str, client: CensTatdClient | HkmaClient | SingStatClient | SnbClient
) -> Offered:
    if isinstance(client, CensTatdClient) and series_id in HK_BY_ID:
        hk = HK_BY_ID[series_id]
        obs = client.series(hk.locator, hk.freq, hk.sv, hk.sv_desc, hk.extra, _EARLIEST)
        return summarise(obs, hk.frequency)
    if isinstance(client, HkmaClient) and series_id in HK_BY_ID:
        hk = HK_BY_ID[series_id]
        return summarise(client.series(hk.locator, hk.sv, _EARLIEST), hk.frequency)
    if isinstance(client, SnbClient) and series_id in SNB_BY_ID:
        sn = SNB_BY_ID[series_id]
        return summarise(client.series(sn.cube, sn.codes, _EARLIEST), sn.frequency)
    if isinstance(client, SingStatClient) and series_id in SG_BY_ID:
        sg = SG_BY_ID[series_id]
        return summarise(singapore_observations(client, sg), sg.frequency)
    raise ValueError(f"no probe for {series_id} with this client")
