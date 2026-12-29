"""Ingest WTO trade volumes and average tariffs: one request per indicator, every economy at once.

The WTO gives current values with no vintages, so each period is dated by the release rule
(`wto_calendar.py`). A change of base would move every value and is held for review (rule 41).
"""

import logging
from collections import defaultdict
from collections.abc import Iterable
from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from app.connectors.wto import WtoClient, WtoError
from app.data.macro_catalog import BY_ID, DEFAULT_OBSERVATION_START, start_for
from app.data.wto_calendar import tariff_release, volume_release
from app.data.wto_ids import WTO_BY_ID
from app.domain.load_checks import LoadHeld
from app.jobs.ingest_fred import IngestResult
from app.stores.macro import MacroStore, SeriesMeta

log = logging.getLogger(__name__)

PUBLISHER = "World Trade Organization"


def ingest(
    client: WtoClient,
    session: Session,
    series_ids: Iterable[str],
    start: date = DEFAULT_OBSERVATION_START,
    today: date | None = None,
) -> list[IngestResult]:
    today = today or datetime.now(UTC).date()
    results: list[IngestResult] = []
    groups: dict[str, list[str]] = defaultdict(list)
    for sid in series_ids:
        if sid in WTO_BY_ID and sid in BY_ID:
            groups[WTO_BY_ID[sid].indicator.code].append(sid)
        else:
            results.append(IngestResult(sid, None, "not a WTO series in the catalog"))
    store = MacroStore(session)
    for code, ids in groups.items():
        try:
            fetched = client.indicator(
                code,
                [WTO_BY_ID[sid].reporter for sid in ids],
                min(start_for(sid, start) for sid in ids),
            )
        except WtoError as exc:
            log.warning("WTO request for %s failed: %s", code, exc)
            results.extend(IngestResult(sid, None, str(exc)) for sid in ids)
            continue
        for sid in ids:
            spec, entry = WTO_BY_ID[sid], BY_ID[sid]
            ind = spec.indicator
            first = start_for(sid, start)
            observations = [(p, v) for p, v in fetched[spec.reporter] if p >= first]
            if not observations:
                results.append(IngestResult(sid, None, f"{sid}: the WTO returned no observations"))
                continue
            meta = SeriesMeta(
                id=sid,
                source="wto",
                title=ind.title,
                units=ind.units,
                frequency=ind.frequency,
                seasonal_adjustment=ind.adjustment,
                country=entry.country,
                dimension=entry.dimension,
                last_updated=None,
                cycle=entry.cycle,
                source_name=PUBLISHER,
                release_name=ind.release,
            )
            release = volume_release if ind.frequency == "Quarterly" else tariff_release
            try:
                rows = store.record_latest(meta, observations, release, today)
            except LoadHeld as exc:
                results.append(IngestResult(sid, None, str(exc)))
                continue
            results.append(IngestResult(sid, rows))
    store.analyze()
    return results
