"""Ingest Ministry of Finance (Japan) series into the point-in-time macro store."""

import logging
from collections.abc import Iterable
from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from app.connectors.boj import BojClient, BojError
from app.connectors.mof import MofClient, MofError
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.data.mof_ids import MOF_BY_ID, bop_release, iip_release, next_business_day
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)

PUBLISHER = "Ministry of Finance, Japan"
WITH_BOJ = "Ministry of Finance, Japan; Bank of Japan"


def ingest(
    client: MofClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
    boj: BojClient | None = None,
) -> list[IngestResult]:
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        spec, entry = MOF_BY_ID.get(series_id), BY_ID.get(series_id)
        if spec is None or entry is None or entry.source != "mof":
            results.append(IngestResult(series_id, None, "not a Ministry of Finance series"))
            continue
        try:
            first = start_for(series_id, start)
            if spec.kind == "iip":
                observations = client.iip(spec.column, first)
            elif spec.kind == "bop":
                observations = client.bop_monthly(int(spec.column), first)
            else:
                observations = client.jgb_yield(spec.column, first)
            if spec.earlier is not None:
                have = min((p for p, _ in observations), default=first)
                with boj or BojClient() as bank:
                    older = bank.series(spec.earlier, first, spec.frequency == "Quarterly")
                observations = [(p, v) for p, v in older if p < have] + observations
            release = {"iip": iip_release, "bop": bop_release}.get(spec.kind, next_business_day)
            meta = SeriesMeta(
                id=series_id,
                source="mof",
                title=spec.title,
                units=spec.units,
                frequency=spec.frequency,
                seasonal_adjustment=spec.adjustment,
                country=entry.country,
                dimension=entry.dimension,
                last_updated=None,
                cycle=entry.cycle,
                source_name=WITH_BOJ if spec.earlier else PUBLISHER,
                release_name=spec.release_name,
            )
            rows = store.record_latest(meta, observations, release, today)
        except (MofError, BojError, LoadHeld) as exc:
            session.rollback()
            log.warning("Ministry of Finance ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        log.info("Ingested %s: %d new or revised periods", series_id, rows)
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results
