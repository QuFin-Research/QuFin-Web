"""From staging to served (rules 41 and 45): a new series goes live only when every check passes.

The first load of a series that needs an intake record is stored as `staged`: no page, score or
duplicate check sees it. `publish` fills in what is now held, checks the record, the declaration,
the stored periods and the other series of the pair, and only then makes it live.
"""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.indicator_concepts import SERIES_CONCEPTS
from app.data.taxonomy import TaxonomyError, canonical_code
from app.domain.admission import needs_record
from app.domain.intake import DEFAULT_START, IntakeRecord, load_records, missing_periods
from app.jobs.intake_check import static_problems, stored_periods, stored_problems
from app.stores.held_loads import HELD, HeldLoadStore
from app.stores.macro import MacroSeriesRow


@dataclass(frozen=True)
class Published:
    series_id: str
    problems: list[str]
    record: IntakeRecord | None = None  # with what is held filled in, to be written to the file


def waiting(session: Session) -> list[str]:
    """New series loaded into staging and not yet published (timed candidates are not these)."""
    ids = session.scalars(select(MacroSeriesRow.id).where(MacroSeriesRow.lifecycle == "staged"))
    return sorted(i for i in ids if needs_record(i))


def with_held(session: Session, rec: IntakeRecord) -> IntakeRecord:
    """The record with the first and last stored period, unless it already states them."""
    periods = stored_periods(session, rec.series_id)
    if rec.held_first or not periods:
        return rec
    return replace(rec, held_first=periods[0].isoformat(), held_last=periods[-1].isoformat())


def publish(
    session: Session,
    series_id: str,
    today: date,
    records: Mapping[str, IntakeRecord] | None = None,
) -> Published:
    row = session.get(MacroSeriesRow, series_id)
    if row is None or row.lifecycle != "staged" or not needs_record(series_id):
        return Published(series_id, ["not a new series waiting in staging"])
    rec = (load_records() if records is None else records).get(series_id)
    if rec is None:
        return Published(series_id, ["no intake record (rule 45)"])
    rec = with_held(session, rec)
    mine = {series_id: rec}
    problems = [
        p.detail
        for p in static_problems(mine, today=today) + stored_problems(session, mine)
        if p.series_id == series_id
    ]
    if row.frequency != rec.frequency:
        problems.append(f"stored as {row.frequency}, the source offers {rec.frequency}")
    if HeldLoadStore(session).latest(series_id, HELD) is not None:
        problems.append("a load of it is held for review")
    concept = SERIES_CONCEPTS.get((row.country, series_id))
    rivals = [
        other
        for other in session.scalars(
            select(MacroSeriesRow.id).where(
                MacroSeriesRow.country == row.country, MacroSeriesRow.lifecycle == "live"
            )
        )
        if concept and SERIES_CONCEPTS.get((row.country, other)) == concept
    ]
    if rivals:
        problems.append(f"{', '.join(rivals)} already serves {row.country} {concept} (rule 16)")
    try:
        code = canonical_code(series_id, row.country, row.frequency, row.seasonal_adjustment)
    except TaxonomyError as exc:
        code = None
        problems.append(str(exc))
    if code and session.scalar(
        select(MacroSeriesRow.id).where(MacroSeriesRow.canonical_code == code)
    ):
        problems.append(f"another series holds the code {code}")
    if problems:
        return Published(series_id, problems)
    row.lifecycle, row.canonical_code = "live", code
    session.commit()
    return Published(series_id, [], rec)


def missing_in(periods: list[date], first: date, last: date, frequency: str) -> int:
    window = [p for p in periods if max(first, DEFAULT_START) <= p <= last]
    return len(missing_periods(window, frequency))
