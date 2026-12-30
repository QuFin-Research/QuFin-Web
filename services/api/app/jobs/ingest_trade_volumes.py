"""Goods trade volumes from four producers' own files (`trade_volume_ids.py`).

Each file holds current values only, so a period is dated by the producer's usual day, erring late
(rule 9).
"""

import logging
from collections.abc import Iterable
from datetime import UTC, date, datetime
from functools import partial

from sqlalchemy.orm import Session

from app.connectors.base import SourceError
from app.connectors.boj_real_trade import BojRealTradeClient
from app.connectors.census_real_trade import CensusRealTradeClient
from app.connectors.dosm import DosmClient
from app.connectors.ssb import SsbClient
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.data.money_archive import OLDER_MONEY
from app.data.trade_volume_archive import OLDER_QUARTERS
from app.data.trade_volume_ids import TRADE_VOLUME_BY_ID, TradeVolume
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.jobs.ingest_national import sg_release
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)

SSB_TABLE = "08241"  # the row for all commodities, seasonally adjusted volume
SSB_MONEY = "10948"  # M3 by holder, seasonally adjusted, monthly from 2008
SSB_BALANCES = "09672"  # current and capital account, quarterly from 1981
type TradeClient = BojRealTradeClient | CensusRealTradeClient | DosmClient | SsbClient
CLIENTS: dict[str, type[TradeClient]] = {
    "boj_trade": BojRealTradeClient,
    "census_trade": CensusRealTradeClient,
    "dosm": DosmClient,
    "ssb": SsbClient,
}


def trade_observations(
    client: TradeClient, spec: TradeVolume, start: date
) -> list[tuple[date, float]]:
    if isinstance(client, SsbClient):
        if spec.concept == "merchandise_trade_balance":
            asked = {"DriftKapita": spec.key, "ContentsCode": "DriftsKapital"}
            return client.series(SSB_BALANCES, asked, start)
        if spec.concept == "money_supply":
            asked = {"Eiersektor": spec.key, "ContentsCode": "M3SesJust"}
            held = client.series(SSB_MONEY, asked, start)
            begins = min((p for p, _ in held), default=start)
            return [o for o in OLDER_MONEY.get(spec.id, ()) if start <= o[0] < begins] + held
        codes = {"ImpEks": spec.key, "ImpEkspGr": "-", "ContentsCode": "VolumindJus"}
        return client.series(SSB_TABLE, codes, start)
    held = client.series(spec.key, start)
    begins = min((p for p, _ in held), default=start)
    return [o for o in OLDER_QUARTERS.get(spec.id, ()) if start <= o[0] < begins] + held


def ingest(
    client: TradeClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
) -> list[IngestResult]:
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        entry, spec = BY_ID.get(series_id), TRADE_VOLUME_BY_ID.get(series_id)
        if entry is None or spec is None or not isinstance(client, CLIENTS[spec.source]):
            results.append(IngestResult(series_id, None, "not a trade volume of this producer"))
            continue
        meta = SeriesMeta(
            id=spec.id,
            source=spec.source,
            title=spec.title,
            units=spec.units,
            frequency=spec.frequency,
            seasonal_adjustment=spec.adjustment,
            country=spec.country,
            dimension=entry.dimension,
            last_updated=None,
            cycle=entry.cycle,
            source_name=spec.publisher,
            release_name=spec.release_name,
        )
        try:
            first = start_for(series_id, start)
            observations = trade_observations(client, spec, first)
            rows = store.record_latest(meta, observations, partial(sg_release, spec), today)
        except (SourceError, LoadHeld) as exc:
            session.rollback()
            log.warning("Trade volume ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results
