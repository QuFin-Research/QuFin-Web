"""Ingest China's factory output and retail sales from the statistics office's releases."""

import logging
from collections.abc import Iterable, Sequence
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.connectors.base import SourceError
from app.connectors.nbs import NbsClient, Release
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START
from app.data.nbs_ids import NBS_BY_ID, NBS_PUBLISHER, NBS_RELEASES
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.jobs.older_history import Older, older_from_fred
from app.stores.macro import OPEN_END, MacroObservationRow, MacroStore, SeriesMeta

log = logging.getLogger(__name__)
USUAL_RELEASE_DAY = 18  # of the next month: used only for months read from the older copy


def observations(kind: str, releases: Sequence[Release]) -> list[tuple[date, float]]:
    """Releases as monthly values, in the unit stored (see `nbs_ids.py` on January and February)."""
    out: list[tuple[date, float]] = []
    for r in releases:
        if kind == "industry":
            out.append((r.period, r.value))
        elif r.two_months:
            half = r.value * 100 / 2  # 100 million yuan to millions
            out += [(r.period.replace(month=1), half), (r.period, half)]
        else:
            out.append((r.period, r.value * 100))
    return out


def usual_release(period: date) -> date:
    return (period + timedelta(days=32)).replace(day=USUAL_RELEASE_DAY)


def _latest_held(session: Session, series_id: str) -> date | None:
    return session.scalar(
        select(func.max(MacroObservationRow.period)).where(
            MacroObservationRow.series_id == series_id,
            MacroObservationRow.realtime_end == OPEN_END,
            MacroObservationRow.value.is_not(None),
        )
    )


def ingest(
    client: NbsClient,
    session: Session,
    series_ids: Iterable[str],
    full: bool = False,
    today: date | None = None,
    older: Older = older_from_fred,
) -> list[IngestResult]:
    """Only the newest releases are read once a series is held; `full` reads them all again."""
    today = today or datetime.now(UTC).date()
    store = MacroStore(session)
    results: list[IngestResult] = []
    for series_id in series_ids:
        spec, entry = NBS_BY_ID.get(series_id), BY_ID.get(series_id)
        if spec is None or entry is None:
            results.append(IngestResult(series_id, None, "not an NBS series in the catalog"))
            continue
        since = None if full else _latest_held(session, series_id)
        try:
            releases = client.releases(
                spec.kind, since or DEFAULT_OBSERVATION_START, NBS_RELEASES[spec.kind]
            )
            published = {r.period: r.published for r in releases}
            published |= {r.period.replace(month=1): r.published for r in releases if r.two_months}
            values = dict(older(series_id, since))
            values.update(observations(spec.kind, releases))  # the office's own page wins
            meta = SeriesMeta(
                id=series_id,
                source=client.source,
                title=spec.title,
                units=spec.units,
                frequency=spec.frequency,
                seasonal_adjustment=spec.adjustment,
                country=entry.country,
                dimension=entry.dimension,
                last_updated=None,
                cycle=entry.cycle,
                source_name=NBS_PUBLISHER,
                release_name=spec.release_name,
            )

            def release_of(period: date, known: dict[date, date] = published) -> date:
                return known.get(period) or usual_release(period)

            rows = store.record_latest(
                meta,
                sorted((p, v) for p, v in values.items() if since is None or p >= since),
                release_of,
                today,
                since=since,
            )
        except (SourceError, LoadHeld) as exc:
            session.rollback()
            log.warning("NBS ingest of %s failed: %s", series_id, exc)
            results.append(IngestResult(series_id, None, str(exc)))
            continue
        log.info("Ingested %s: %d new or revised months", series_id, rows)
        results.append(IngestResult(series_id, rows))
    store.analyze()
    return results
