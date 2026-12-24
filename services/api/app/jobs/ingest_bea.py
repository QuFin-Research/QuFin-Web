"""Ingest BEA international transactions and investment position into the macro store."""

import logging
from collections.abc import Iterable
from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from app.connectors.bea import BeaClient, BeaError
from app.data.bea_calendar import quarterly_release
from app.data.bea_ids import BEA_BY_ID, BEA_PUBLISHER, BEA_RELEASE
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)


def ingest(
    client: BeaClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
) -> list[IngestResult]:
    """Each series in its own transaction; one failure does not stop the rest."""
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        spec = BEA_BY_ID.get(series_id)
        entry = BY_ID.get(series_id)
        if spec is None or entry is None or entry.source != "bea":
            results.append(IngestResult(series_id, None, "not a BEA series in the catalog"))
            continue
        try:
            first = start_for(series_id, start)
            if spec.dataset == "ITA":
                fetched = client.ita(spec.code, first)
            else:
                fetched = client.iip(spec.code, first)
            meta = SeriesMeta(
                id=series_id,
                source="bea",
                title=fetched.title,
                units=fetched.units,
                frequency="Quarterly",
                seasonal_adjustment=(
                    "Seasonally Adjusted" if spec.dataset == "ITA" else "Not Seasonally Adjusted"
                ),
                country=entry.country,
                dimension=entry.dimension,
                last_updated=None,
                cycle=entry.cycle,
                source_name=BEA_PUBLISHER,
                release_name=BEA_RELEASE,
            )
            rows = store.record_latest(meta, fetched.observations, quarterly_release, today)
        except (BeaError, LoadHeld) as exc:
            session.rollback()
            log.warning("BEA ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        log.info("Ingested %s: %d new or revised quarters", series_id, rows)
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results
