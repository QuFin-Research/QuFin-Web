"""Ingest euro area series from the ECB Data Portal into the point-in-time macro store."""

import logging
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from app.connectors.ecb import EcbClient
from app.connectors.sdmx import SdmxError, SdmxSeries
from app.data.ecb_bop_ids import ECB_BOP
from app.data.ecb_calendar import (
    bop_release,
    bop_stock_release,
    daily_release,
    hicp_release,
    m3_release,
    policy_rate_release,
    property_release,
    reserves_release,
)
from app.data.ecb_country_ids import ECB_COUNTRY_SERIES
from app.data.ecb_reserves_ids import ECB_RESERVES_XGOLD
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class EcbSeries:
    frequency: str
    # Verified from each key's adjustment dimension and the ECB's series notes.
    seasonal_adjustment: str
    source_name: str
    release_name: str
    release_of: Callable[[date], date]
    units: str = ""  # when the dataset has no UNIT attribute (BPS: the key's EUR and UNIT_MULT)


_HICP = EcbSeries(
    "Monthly",
    "Not Seasonally Adjusted",
    "Eurostat",
    "HICP (flash estimate, then final)",
    hicp_release,
)

# Catalog id = dataflow + "." + series key, as the ECB names it.
SERIES: dict[str, EcbSeries] = {
    "FM.D.U2.EUR.4F.KR.DFR.LEV": EcbSeries(
        "Daily",
        "Not Seasonally Adjusted",
        "European Central Bank",
        "Monetary policy decisions",
        policy_rate_release,
    ),
    "HICP.M.U2.N.000000.4D0.ANR": _HICP,
    "HICP.M.U2.N.XEF000.4D0.ANR": _HICP,
    # The AAA euro-area government bond yield curve and the CISS (served from 2 Dec 2026): daily,
    # published the next business day.
    **{
        series_id: EcbSeries(
            "Daily",
            "Not Seasonally Adjusted",
            "European Central Bank",
            "ECB euro area yield curves" if series_id.startswith("YC.") else "ECB CISS",
            daily_release,
        )
        for series_id in (
            "YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y",
            "YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y",
            "YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_3M",
            "CISS.D.U2.Z0Z.4F.EC.SS_CIN.IDX",
        )
    },
    **{
        s.id: EcbSeries(
            s.frequency,
            s.adjustment,
            "European Central Bank",
            "ECB euro area balance of payments",
            bop_release if s.frequency == "Monthly" else bop_stock_release,
            units="Millions of Euro",
        )
        for s in ECB_BOP
    },
    ECB_RESERVES_XGOLD.id: EcbSeries(
        "Monthly",
        "Not Seasonally Adjusted",
        "European Central Bank",
        "Eurosystem international reserves",
        reserves_release,
        units="Millions of US Dollars",
    ),
    "BSI.M.U2.Y.V.M30.X.1.U2.2300.Z01.E": EcbSeries(
        "Monthly",
        "Seasonally and Working Day Adjusted",
        "European Central Bank",
        "Monetary developments in the euro area",
        m3_release,
    ),
    # Loans come out with the monetary developments release.
    **{
        series_id: EcbSeries(
            "Monthly",
            "Seasonally and Working Day Adjusted",
            "European Central Bank",
            "Monetary developments in the euro area",
            m3_release,
        )
        for series_id in (
            "BSI.M.U2.Y.U.A20.A.1.U2.2240.Z01.E",
            "BSI.M.U2.Y.U.A21.A.1.U2.2250.Z01.E",
        )
    },
    "RESC.Q.I9._T.N._TC.TVAL.4F0.TH.N.IX": EcbSeries(
        "Quarterly",
        "Not Seasonally Adjusted",
        "European Central Bank",
        "ECB commercial property price indicator",
        property_release,
        units="Index",
    ),
    # One country's series: the bank loans come out with the euro area's, the monthly stress index
    # is dated as late as they are.
    **{
        s.id: EcbSeries(
            s.frequency,
            "Not Seasonally Adjusted",
            "European Central Bank",
            s.release_name,
            daily_release if s.frequency == "Daily" else m3_release,
        )
        for s in ECB_COUNTRY_SERIES
    },
}


def _units(attributes: dict[str, str]) -> str:
    unit, mult = attributes.get("UNIT", ""), attributes.get("UNIT_MULT", "")
    return f"{mult} of {unit}" if mult and mult != "Units" else unit


def _reserves_xgold(client: EcbClient, start: date) -> SdmxSeries:
    """Total reserve assets less gold, for the months both are published."""
    d = ECB_RESERVES_XGOLD
    total = client.series("RAS", d.total_key, start)
    gold = {p: v for p, v in client.series("RAS", d.minus_key, start).observations if v is not None}
    rows: list[tuple[date, float | None]] = [
        (period, value - gold[period])
        for period, value in total.observations
        if value is not None and period in gold
    ]
    return replace(total, title=d.title, observations=rows)


def ingest(
    client: EcbClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
) -> list[IngestResult]:
    """Each series in its own transaction; one failure does not stop the rest."""
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results = []
    for series_id in series_ids:
        entry, spec = BY_ID.get(series_id), SERIES.get(series_id)
        if entry is None or entry.source != "ecb" or spec is None:
            results.append(IngestResult(series_id, None, "not an ECB series in the catalog"))
            continue
        flow, key = series_id.split(".", 1)
        try:
            if series_id == ECB_RESERVES_XGOLD.id:
                fetched = _reserves_xgold(client, start)
            else:
                fetched = client.series(flow, key, start)
        except SdmxError as exc:
            session.rollback()
            log.warning("ECB ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        meta = SeriesMeta(
            id=series_id,
            source="ecb",
            title=fetched.title,
            units=spec.units or _units(fetched.attributes),
            frequency=spec.frequency,
            seasonal_adjustment=spec.seasonal_adjustment,
            country=entry.country,
            dimension=entry.dimension,
            last_updated=None,
            cycle=entry.cycle,
            source_name=spec.source_name,
            release_name=spec.release_name,
        )
        # Days with no value (none expected) are not stored as zero or carried forward.
        observations = [(p, v) for p, v in fetched.observations if v is not None]
        try:
            rows = store.record_latest(meta, observations, spec.release_of, today)
        except LoadHeld as exc:
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        log.info("Ingested %s: %d new or revised periods", series_id, rows)
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results
