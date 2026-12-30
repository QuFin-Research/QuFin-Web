"""Ingest the Bank of Japan's own series into the point-in-time macro store."""

import logging
from collections.abc import Iterable
from datetime import UTC, date, datetime
from functools import partial

from sqlalchemy.orm import Session

from app.connectors.boj import BojClient, BojError
from app.data.boj_ids import BOJ_BY_ID, BOJ_COUNTRY, BOJ_PUBLISHER, BojSeries, boj_release
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.data.money_archive import OLDER_MONEY
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)


def boj_observations(client: BojClient, spec: BojSeries, start: date) -> list[tuple[date, float]]:
    """The Bank's own values, after the older months another publisher holds (rule 40)."""
    held = client.series(spec.code, start, spec.frequency == "Quarterly", db=spec.db)
    begins = min(p for p, _ in held) if held else start
    return [o for o in OLDER_MONEY.get(spec.id, ()) if start <= o[0] < begins] + held


def ingest(
    client: BojClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
) -> list[IngestResult]:
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        entry, spec = BY_ID.get(series_id), BOJ_BY_ID.get(series_id)
        if entry is None or spec is None:
            results.append(IngestResult(series_id, None, "not a Bank of Japan series"))
            continue
        meta = SeriesMeta(
            id=spec.id,
            source="boj",
            title=spec.title,
            units=spec.units,
            frequency=spec.frequency,
            seasonal_adjustment=spec.adjustment,
            country=BOJ_COUNTRY,
            dimension=entry.dimension,
            last_updated=None,
            cycle=entry.cycle,
            source_name=BOJ_PUBLISHER,
            release_name=spec.release_name,
        )
        try:
            observations = boj_observations(client, spec, start_for(series_id, start))
            release = partial(boj_release, months_later=spec.months_later)
            rows = store.record_latest(meta, observations, release, today)
        except (BojError, LoadHeld) as exc:
            session.rollback()
            log.warning("Bank of Japan ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results
