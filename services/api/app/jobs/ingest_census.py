"""Ingest Census Bureau economic indicators into the point-in-time macro store."""

import logging
from collections.abc import Iterable
from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from app.connectors.census import (
    CensusCalendarClient,
    CensusClient,
    CensusError,
    parse_construction_file,
)
from app.data.census_calendar import RELEASES
from app.data.census_ids import CENSUS_BY_ID, CENSUS_PUBLISHER, CONSTRUCTION_FILES
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)


def ingest(
    client: CensusClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
    site: CensusCalendarClient | None = None,
) -> list[IngestResult]:
    """Each series in its own transaction; one failure does not stop the rest."""
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        spec = CENSUS_BY_ID.get(series_id)
        entry = BY_ID.get(series_id)
        if spec is None or entry is None or entry.source != "census":
            results.append(IngestResult(series_id, None, "not a Census series in the catalog"))
            continue
        try:
            fetched = client.series(
                spec.dataset,
                spec.data_type,
                spec.category,
                spec.seasonally_adjusted,
                start_for(series_id, start),
                quarterly=spec.frequency == "Quarterly",
            )
            observations = fetched.observations
            if site is not None and series_id in CONSTRUCTION_FILES:
                name, column = CONSTRUCTION_FILES[series_id]
                have = min(p for p, _ in observations)
                older = parse_construction_file(site.construction_file(name), column)
                observations = [
                    (p, v) for p, v in older if p < have and p >= start_for(series_id, start)
                ] + observations
            meta = SeriesMeta(
                id=series_id,
                source="census",
                title=_title(spec.concept),
                units=spec.units,
                frequency=spec.frequency,
                seasonal_adjustment=(
                    "Seasonally Adjusted" if spec.seasonally_adjusted else "Not Seasonally Adjusted"
                ),
                country=entry.country,
                dimension=entry.dimension,
                last_updated=None,
                cycle=entry.cycle,
                source_name=CENSUS_PUBLISHER,
                release_name=spec.release,
            )
            rows = store.record_latest(meta, observations, RELEASES[spec.dataset], today)
        except (CensusError, LoadHeld) as exc:
            session.rollback()
            log.warning("Census ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        log.info("Ingested %s: %d new or revised periods", series_id, rows)
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results


def _title(concept: str) -> str:
    return concept.replace("_", " ").capitalize()
