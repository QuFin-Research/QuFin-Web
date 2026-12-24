"""Ingest MLIT (Japan) real estate price indices into the point-in-time macro store."""

import logging
from collections.abc import Iterable
from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from app.connectors.mlit import MlitClient, MlitError
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.data.mlit_ids import DIMENSION, MLIT_BY_ID, UNITS, quarter_release, release
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)

PUBLISHER = "Ministry of Land, Infrastructure, Transport and Tourism, Japan"


def ingest(
    client: MlitClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
) -> list[IngestResult]:
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        spec, entry = MLIT_BY_ID.get(series_id), BY_ID.get(series_id)
        if spec is None or entry is None or entry.source != "mlit":
            results.append(IngestResult(series_id, None, "not an MLIT series"))
            continue
        try:
            first = start_for(series_id, start)
            if spec.kind == "residential":
                observations = client.residential(first)
            else:
                observations = client.commercial(first)
            meta = SeriesMeta(
                id=series_id,
                source="mlit",
                title=spec.title,
                units=UNITS,
                frequency=spec.frequency,
                seasonal_adjustment="Not Seasonally Adjusted",
                country=entry.country,
                dimension=DIMENSION,
                last_updated=None,
                cycle=entry.cycle,
                source_name=PUBLISHER,
                release_name=spec.release_name,
            )
            rule = release if spec.frequency == "Monthly" else quarter_release
            rows = store.record_latest(meta, observations, rule, today)
        except (MlitError, LoadHeld) as exc:
            session.rollback()
            log.warning("MLIT ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        log.info("Ingested %s: %d new or revised periods", series_id, rows)
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results
