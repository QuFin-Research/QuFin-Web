"""The checks of rule 45: the intake record against the catalog, the notes and the database."""

import csv
from dataclasses import dataclass
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.macro_catalog import CATALOG
from app.data.match_quality import HISTORY_NOTES
from app.domain.contract import DECLARATIONS
from app.domain.intake import (
    DEFAULT_START,
    MIN_SEARCHES,
    IntakeRecord,
    legacy_intact,
    load_legacy,
    load_records,
    missing_periods,
    record_problems,
)
from app.jobs.probe import PROBE_SOURCES
from app.stores.macro import OPEN_END, MacroObservationRow, MacroSeriesRow

_NOTHING_EARLIER = ("nothing earlier", "no earlier")


@dataclass(frozen=True)
class Problem:
    series_id: str
    detail: str


def _declarations() -> dict[str, tuple[str, str, str]]:
    if not DECLARATIONS.exists():
        return {}
    with DECLARATIONS.open(newline="", encoding="utf-8") as fh:
        rows = csv.reader(fh)
        next(rows, None)
        return {r[0]: (r[1], r[2], r[3]) for r in rows if len(r) >= 4}


def static_problems(
    records: dict[str, IntakeRecord] | None = None,
    legacy: frozenset[str] | None = None,
    today: date | None = None,
) -> list[Problem]:
    """Rule 45 from the files alone (continuous integration and the doctor)."""
    records = load_records() if records is None else records
    today = today or datetime.now(UTC).date()
    out: list[Problem] = []
    if legacy is None:
        legacy = load_legacy()
        if not legacy_intact():
            out.append(
                Problem(
                    "docs/intake-legacy-series.txt",
                    "the closed list of older series was edited; a series leaves it by getting "
                    "an intake record, and none is ever added",
                )
            )
    declared = _declarations()
    catalog = {s.id: s for s in CATALOG}
    for series_id, entry in catalog.items():
        if series_id in legacy:
            continue
        rec = records.get(series_id)
        if rec is None:
            out.append(Problem(series_id, "no intake record (rule 45)"))
            continue
        if entry.source not in PROBE_SOURCES:
            out.append(Problem(series_id, f"no probe for source {entry.source}: add one first"))
    for series_id, rec in records.items():
        if series_id not in catalog:
            out.append(Problem(series_id, "intake record for a series not in the catalog"))
            continue
        note = HISTORY_NOTES.get(series_id, "")
        out += [Problem(series_id, p) for p in record_problems(rec, bool(note), today)]
        if any(w in note.lower() for w in _NOTHING_EARLIER) and (
            rec.open_search or len(rec.searches()) < MIN_SEARCHES
        ):
            out.append(
                Problem(series_id, "the note says nothing earlier without a recorded search")
            )
        decl = declared.get(series_id)
        if decl is None:
            out.append(Problem(series_id, "no coverage declaration (rule 41)"))
        elif decl != (rec.offered_first_in_scope, rec.offered_last, rec.frequency):
            out.append(Problem(series_id, f"declaration {decl} differs from the probed record"))
    return out


def stored_periods(session: Session, series_id: str) -> list[date]:
    """The periods with a value today. A stored "no value" (a holiday the source lists, or a figure
    it has withdrawn) is not a held period, as the probe counts it."""
    return sorted(
        session.scalars(
            select(MacroObservationRow.period)
            .where(
                MacroObservationRow.series_id == series_id,
                MacroObservationRow.realtime_end == OPEN_END,
                MacroObservationRow.value.is_not(None),
            )
            .distinct()
        )
    )


def stored_problems(
    session: Session, records: dict[str, IntakeRecord] | None = None
) -> list[Problem]:
    """The record against the stored series. The record states what was held on the day of the
    load, so newer periods are expected; the start may not move, the end may not go back, and no
    period may be missing beyond those the record explains."""
    records = load_records() if records is None else records
    out: list[Problem] = []
    for series_id, rec in records.items():
        if session.get(MacroSeriesRow, series_id) is None or not rec.held_first:
            continue  # not loaded in this database, or not published yet
        periods = stored_periods(session, series_id)
        if not periods:
            out.append(Problem(series_id, "has an intake record but no stored observations"))
            continue
        held_first, held_last = periods[0].isoformat(), periods[-1].isoformat()
        if held_first != rec.held_first or held_last < rec.held_last:
            out.append(
                Problem(
                    series_id,
                    f"stored {held_first}..{held_last} differs from the record "
                    f"{rec.held_first}..{rec.held_last}",
                )
            )
        missing = len(missing_periods([p for p in periods if p >= DEFAULT_START], rec.frequency))
        if str(missing) != rec.missing_periods:
            out.append(
                Problem(
                    series_id,
                    f"{missing} periods missing in storage, record says {rec.missing_periods}",
                )
            )
    return out
