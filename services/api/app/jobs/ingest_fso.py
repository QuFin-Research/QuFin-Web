"""Ingest Swiss Federal Statistical Office series into the point-in-time macro store."""

import calendar
import logging
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from functools import partial

from sqlalchemy.orm import Session

from app.connectors.fso import FsoClient, FsoError
from app.data.fso_ids import FSO_BY_ID, FSO_PUBLISHER, FsoSeries
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)


def release_date(spec: FsoSeries, period: date) -> date:
    """The period's release: `spec.release` months after its first month, on that day, or the
    next business day (rule 9: late is safe)."""
    months, day = spec.release
    month = period.month - 1 + months
    year, mon = period.year + month // 12, month % 12 + 1
    due = date(year, mon, min(day, calendar.monthrange(year, mon)[1]))
    while due.weekday() > 4:
        due += timedelta(days=1)
    return due


def ingest(
    client: FsoClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
) -> list[IngestResult]:
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        spec, entry = FSO_BY_ID.get(series_id), BY_ID.get(series_id)
        if spec is None or entry is None or entry.source != "fso":
            results.append(IngestResult(series_id, None, "not a Federal Statistical Office series"))
            continue
        try:
            observations = client.series(spec.flow, spec.key, start_for(series_id, start))
            meta = SeriesMeta(
                id=series_id,
                source="fso",
                title=spec.title,
                units=spec.units,
                frequency=spec.frequency,
                seasonal_adjustment=spec.adjustment,
                country=entry.country,
                dimension=entry.dimension,
                last_updated=None,
                cycle=entry.cycle,
                source_name=FSO_PUBLISHER,
                release_name=spec.release_name,
            )
            rows = store.record_latest(meta, observations, partial(release_date, spec), today)
        except (FsoError, LoadHeld) as exc:
            session.rollback()
            log.warning("FSO ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        log.info("Ingested %s: %d new or revised periods", series_id, rows)
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results
