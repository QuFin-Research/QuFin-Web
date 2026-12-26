"""Ingest EIA series (petroleum, gas storage, oil outlook) into the point-in-time macro store."""

import logging
from collections.abc import Iterable
from datetime import UTC, date, datetime
from functools import partial

from sqlalchemy.orm import Session

from app.connectors.eia import UNITS, EiaClient, EiaError
from app.data.commodity_calendar import steo_release
from app.data.commodity_ids import ENERGY_BY_ID, STEO, EnergySeries
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.data.release_times import release_day
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)

PUBLISHER = "U.S. Energy Information Administration"
RELEASE = "Weekly Petroleum Status Report"


def energy_observations(
    client: EiaClient, spec: EnergySeries, start: date | None, today: date
) -> list[tuple[date, float]]:
    """A gas storage or outlook series, as stored: the outlook's file runs to the end of next
    year, so a month is kept only once an outlook published after it ended is out."""
    units = UNITS.get(spec.raw_units, spec.raw_units)
    fetched = client.series(spec.route, spec.id, start)
    if fetched.units != units:
        raise EiaError(f"{spec.id}: the EIA gives {fetched.units!r}, expected {units!r}")
    return [
        (p, v)
        for p, v in fetched.observations
        if v is not None and (spec.release != STEO or steo_release(p) <= today)
    ]


def _released(series_id: str, period: date) -> date:
    day = release_day(series_id, "eia", period)
    if day is None:
        raise EiaError(f"{series_id} has no release rule")
    return day


def ingest(
    client: EiaClient,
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
        entry = BY_ID.get(series_id)
        if entry is None or entry.source != "eia":
            results.append(IngestResult(series_id, None, "not an EIA series in the catalog"))
            continue
        try:
            spec = ENERGY_BY_ID.get(series_id)
            observations: list[tuple[date, float | None]]
            if spec is None:
                fetched = client.weekly_petroleum(series_id, start)
                observations, title, units = fetched.observations, fetched.title, fetched.units
            else:
                first = start_for(series_id, start)
                observations = list(energy_observations(client, spec, first, today))
                title, units = spec.title, spec.units
        except EiaError as exc:
            session.rollback()
            log.warning("EIA ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        meta = SeriesMeta(
            id=series_id,
            source="eia",
            title=title,
            units=units,
            frequency="Weekly" if spec is None else spec.frequency,
            seasonal_adjustment="Not Seasonally Adjusted",
            country=entry.country,
            dimension=entry.dimension,
            last_updated=None,
            cycle=entry.cycle,
            source_name=PUBLISHER,
            release_name=RELEASE if spec is None else spec.release,
        )
        try:
            rows = store.record_latest(meta, observations, partial(_released, series_id), today)
        except LoadHeld as exc:
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        log.info("Ingested %s: %d new or revised periods", series_id, rows)
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results
