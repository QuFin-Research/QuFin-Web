"""The checks of rule 45: the intake record against the catalog, the notes and the database."""

import csv
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.macro_catalog import CATALOG
from app.data.match_quality import HISTORY_NOTES
from app.domain.contract import DECLARATIONS
from app.domain.intake import (
    DEFAULT_START,
    MIN_SEARCHES,
    IntakeRecord,
    load_legacy,
    load_records,
    missing_periods,
    record_problems,
)
from app.jobs.probe import PROBE_SOURCES
from app.stores.macro import MacroObservationRow, MacroSeriesRow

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
) -> list[Problem]:
    """Rule 45 from the files alone (continuous integration and the doctor)."""
    records = load_records() if records is None else records
    legacy = load_legacy() if legacy is None else legacy
    declared = _declarations()
    out: list[Problem] = []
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
        out += [Problem(series_id, p) for p in record_problems(rec, bool(note))]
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


def stored_problems(
    session: Session, records: dict[str, IntakeRecord] | None = None
) -> list[Problem]:
    """The record against the stored series: first, last and missing periods."""
    records = load_records() if records is None else records
    out: list[Problem] = []
    for series_id, rec in records.items():
        if session.get(MacroSeriesRow, series_id) is None:
            continue  # not loaded in this database
        periods = sorted(
            session.scalars(
                select(MacroObservationRow.period)
                .where(MacroObservationRow.series_id == series_id)
                .distinct()
            )
        )
        if not periods:
            out.append(Problem(series_id, "has an intake record but no stored observations"))
            continue
        held_first, held_last = periods[0].isoformat(), periods[-1].isoformat()
        if (held_first, held_last) != (rec.held_first, rec.held_last):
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
