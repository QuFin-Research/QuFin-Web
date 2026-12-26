"""Ingest IMF series (International Liquidity, Consumer Prices) into the point-in-time store."""

import logging
import time
from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime
from functools import partial

from sqlalchemy.orm import Session

from app.connectors.base import SourceError
from app.connectors.imf import IL_FLOW, ImfClient
from app.connectors.sdmx import SdmxError
from app.data.imf_calendar import imf_quarterly_release, imf_release
from app.data.imf_flow_ids import IMF_FLOW_BY_ID, ImfFlowSeries
from app.data.imf_outlook_archive import OLDER_YEARS
from app.data.imf_outlook_ids import (
    OUTLOOK_FLOW,
    OUTLOOK_IDS,
    OUTLOOK_INDICATORS,
    last_actual_year,
    outlook_release,
)
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.data.macro_ids import IMF_CPI, IMF_CPI_FLOW, IMF_CPI_KEY
from app.data.reserves_ids import IMF_RESERVES
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.jobs.older_history import Older, older_from_fred
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)

PUBLISHER = "International Monetary Fund (from national central banks)"
OUTLOOK_PUBLISHER = "International Monetary Fund (IMF staff, from national governments)"
RELEASE = "International Liquidity (IMF)"
INDICATOR = "RXF11_REVS"  # reserves excluding gold
CPI_PUBLISHER = "International Monetary Fund (from national statistics offices)"
CPI_RELEASE = "Consumer Price Index (IMF)"
# The IMF's UNIT dimension, as the units text QuFin stores. Values come in units of the
# currency: the SCALE attribute ("Millions") is a display hint only, checked against FRED's
# copies on 7 Nov 2026, so nothing is rescaled.
UNITS = {"USD": "U.S. Dollars"}
PAUSE_SECONDS = 1.0


def actual_years(client: ImfClient, spec: ImfFlowSeries) -> list[tuple[date, float]]:
    """The outlook's years up to the last actual one: a forecast is never stored. Zeros before the
    first figure mean that there is none (Congo's debt is 0 to 1999, then 145% of GDP)."""
    name = spec.key.removesuffix(".A")
    mark, values = client.outlook(spec.flow, OUTLOOK_INDICATORS).get(name, (None, {}))
    if mark is None:
        raise SdmxError(f"{name}: the IMF names no last actual year, so nothing is loaded")
    last = last_actual_year(name[:3], mark)
    years = sorted(y for y in values if y <= last)
    while years and values[years[0]] == 0:
        years.pop(0)
    return [(date(y, 1, 1), values[y]) for y in years]


def flow_observations(
    client: ImfClient, spec: ImfFlowSeries, start: date | None
) -> list[tuple[date, float]]:
    """One table row, less `minus_key`, after the older table's unbroken months before it."""
    if spec.flow == OUTLOOK_FLOW:
        found = [*OLDER_YEARS.get(spec.id, ()), *actual_years(client, spec)]
        return [(p, v) for p, v in found if start is None or p >= start]

    def read(flow: str, key: str) -> dict[date, float]:
        found = client.series(flow, key, start).observations
        return {p: v for p, v in found if v is not None}

    values = read(spec.flow, spec.key)
    if spec.minus_key:
        less = read(spec.flow, spec.minus_key)
        values = {p: v - less[p] for p, v in values.items() if p in less}
    if spec.older[0] and values:
        first = min(values)
        before = read(*spec.older)
        month = first
        while True:
            year, m = (month.year - 1, 12) if month.month == 1 else (month.year, month.month - 1)
            month = date(year, m, 1)
            if month not in before:
                break
            values[month] = before[month]
    return sorted(values.items())


def _ingest_flow(
    client: ImfClient,
    store: MacroStore,
    series_id: str,
    start: date,
    today: date,
    older: Older,
) -> int:
    spec, entry = IMF_FLOW_BY_ID[series_id], BY_ID[series_id]
    fetched = flow_observations(client, spec, start)
    meta = SeriesMeta(
        id=series_id,
        source="imf",
        title=spec.title,
        units=spec.units,
        frequency=spec.frequency,
        seasonal_adjustment="Not Seasonally Adjusted",
        country=entry.country,
        dimension=entry.dimension,
        last_updated=None,
        cycle=entry.cycle,
        source_name=OUTLOOK_PUBLISHER if series_id in OUTLOOK_IDS else PUBLISHER,
        release_name=spec.release,
    )
    observations = older(series_id, start)
    observations += fetched
    rule: Callable[[date], date]
    if series_id in OUTLOOK_IDS:
        rule = partial(outlook_release, OUTLOOK_IDS[series_id][1])
    else:
        rule = imf_quarterly_release if spec.frequency == "Quarterly" else imf_release
    return store.record_latest(meta, observations, rule, today)


def ingest(
    client: ImfClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
    sleep: Callable[[float], None] = time.sleep,
    older: Older = older_from_fred,
) -> list[IngestResult]:
    """Each series in its own request and transaction; one failure does not stop the rest."""
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results = []
    for i, series_id in enumerate(series_ids):
        entry = BY_ID.get(series_id)
        if entry is not None and series_id in IMF_FLOW_BY_ID:
            if series_id not in OUTLOOK_IDS:  # the outlook is one request for every series
                sleep(PAUSE_SECONDS)
            try:
                rows = _ingest_flow(
                    client, store, series_id, start_for(series_id, start), today, older
                )
                results.append(IngestResult(series_id, rows))
            except (SourceError, LoadHeld) as exc:
                session.rollback()
                results.append(IngestResult(series_id, None, str(exc)))
            continue
        area = IMF_RESERVES.get(series_id) or IMF_CPI.get(series_id)
        if entry is None or entry.source != "imf" or area is None:
            results.append(IngestResult(series_id, None, "not an IMF series in the catalog"))
            continue
        if i:
            sleep(PAUSE_SECONDS)
        cpi = series_id in IMF_CPI
        try:
            if cpi:
                fetched = client.series(
                    IMF_CPI_FLOW, IMF_CPI_KEY.format(area=area), start_for(series_id, start)
                )
                units = "Percentage change"  # annual rate (YOY_PCH_PA_PT), all items
            else:
                fetched = client.series(
                    IL_FLOW, f"{area}.{INDICATOR}.USD.M", start_for(series_id, start)
                )
                units = UNITS[fetched.dimensions.get("UNIT", "USD")]
        except (SdmxError, KeyError) as exc:
            session.rollback()
            log.warning("IMF ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        meta = SeriesMeta(
            id=series_id,
            source="imf",
            title=(
                f"Consumer prices (all items, annual rate of change), {area}"
                if cpi
                else f"Reserves excluding gold, {area}"
            ),
            units=units,
            frequency="Monthly",
            seasonal_adjustment="Not Seasonally Adjusted",
            country=entry.country,
            dimension=entry.dimension,
            last_updated=None,
            cycle=entry.cycle,
            source_name=CPI_PUBLISHER if cpi else PUBLISHER,
            release_name=CPI_RELEASE if cpi else RELEASE,
        )
        observations = [(p, v) for p, v in fetched.observations if v is not None]
        try:
            rows = store.record_latest(meta, observations, imf_release, today)
        except LoadHeld as exc:
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        log.info("Ingested %s: %d new or revised months", series_id, rows)
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results
