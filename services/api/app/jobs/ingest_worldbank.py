"""Ingest World Bank annual indicators and monthly commodity prices into the macro store.

One request per indicator and batch of at most ten countries. The World Bank gives current values
with no vintages, so each year is dated by the release rule (`worldbank_calendar.py`).
"""

import logging
import time
from collections import defaultdict
from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from app.connectors.pinksheet import PinkSheetClient, PinkSheetError
from app.connectors.worldbank import MAX_COUNTRIES_PER_REQUEST, WorldBankClient, WorldBankError
from app.data.commodity_calendar import pink_sheet_release
from app.data.commodity_ids import PINK_SHEET, PRICE_BY_ID, PriceSeries
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.data.worldbank_calendar import annual_release
from app.data.worldbank_ids import WB_BY_ID
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)

PUBLISHER = "World Bank (from national sources)"
PRICE_PUBLISHER = "World Bank (from exchanges and price providers)"
RELEASE = "World Development Indicators"
PAUSE_SECONDS = 3.0


def monthly_prices(client: PinkSheetClient, spec: PriceSeries) -> list[tuple[date, float]]:
    """One commodity price as stored. A changed heading or unit stops it (rule 42)."""
    found = client.prices().get(spec.column)
    if found is None:
        raise PinkSheetError(f"{spec.id}: the price file has no column {spec.column!r}")
    unit, months = found
    if unit != spec.unit:
        raise PinkSheetError(f"{spec.id}: the price file gives {unit!r}, expected {spec.unit!r}")
    return [(p, v) for p, v in months if spec.first is None or p >= spec.first]


def ingest_prices(
    client: PinkSheetClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
) -> list[IngestResult]:
    """The commodity prices; the workbook is read once for all of them."""
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results = []
    for sid in series_ids:
        spec, entry = PRICE_BY_ID[sid], BY_ID[sid]
        first = start_for(sid, start)
        try:
            months = [(p, v) for p, v in monthly_prices(client, spec) if p >= first]
            meta = SeriesMeta(
                id=sid,
                source="worldbank",
                title=spec.title,
                units=spec.units,
                frequency="Monthly",
                seasonal_adjustment="Not Seasonally Adjusted",
                country=entry.country,
                dimension=entry.dimension,
                last_updated=None,
                cycle=entry.cycle,
                source_name=PRICE_PUBLISHER,
                release_name=PINK_SHEET,
            )
            rows = store.record_latest(meta, months, pink_sheet_release, today)
        except (PinkSheetError, LoadHeld) as exc:
            log.warning("World Bank price %s failed: %s", sid, exc)
            results.append(IngestResult(sid, None, str(exc)))
            continue
        results.append(IngestResult(sid, rows))
    store.analyze()
    return results


def ingest(
    client: WorldBankClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> list[IngestResult]:
    """One request per indicator and ten countries; each series in its own commit."""
    today = today or datetime.now(UTC).date()
    wanted = list(series_ids)
    results = [
        IngestResult(sid, None, "not a World Bank series in the catalog")
        for sid in wanted
        if sid not in WB_BY_ID or sid not in BY_ID
    ]
    groups: dict[str, list[str]] = defaultdict(list)
    for sid in wanted:
        if sid in WB_BY_ID and sid in BY_ID:
            groups[WB_BY_ID[sid].indicator.code].append(sid)
    store = MacroStore(session)
    refused = False
    requests = 0
    for code, ids in groups.items():
        for i in range(0, len(ids), MAX_COUNTRIES_PER_REQUEST):
            batch = ids[i : i + MAX_COUNTRIES_PER_REQUEST]
            if refused:
                results.extend(
                    IngestResult(sid, None, "not requested: the World Bank refused a request")
                    for sid in batch
                )
                continue
            if requests:
                sleep(PAUSE_SECONDS)
            requests += 1
            countries = [WB_BY_ID[sid].iso3 for sid in batch]
            try:
                fetched = client.indicator(
                    code, countries, min(start_for(sid, start) for sid in batch)
                )
            except WorldBankError as exc:
                log.warning("World Bank request for %s failed: %s", code, exc)
                results.extend(IngestResult(sid, None, str(exc)) for sid in batch)
                refused = "refused" in str(exc) or "429" in str(exc) or "403" in str(exc)
                continue
            for sid in batch:
                spec = WB_BY_ID[sid]
                entry = BY_ID[sid]
                first = start_for(sid, start)
                observations = [(p, v) for p, v in fetched.get(spec.iso3, []) if p >= first]
                if not observations:
                    results.append(
                        IngestResult(sid, None, f"{sid}: the World Bank returned no observations")
                    )
                    continue
                meta = SeriesMeta(
                    id=sid,
                    source="worldbank",
                    title=spec.indicator.title,
                    units=spec.indicator.units,
                    frequency="Annual",
                    seasonal_adjustment="Not Seasonally Adjusted",
                    country=entry.country,
                    dimension=entry.dimension,
                    last_updated=None,
                    cycle=entry.cycle,
                    source_name=PUBLISHER,
                    release_name=RELEASE,
                )
                try:
                    rows = store.record_latest(meta, observations, annual_release, today)
                except LoadHeld as exc:
                    results.append(IngestResult(sid, None, str(exc)))
                    continue
                log.info("Ingested %s: %d new or revised years", sid, rows)
                results.append(IngestResult(sid, rows))
    store.analyze()
    return results
