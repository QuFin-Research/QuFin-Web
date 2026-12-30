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
from app.data.macro_catalog import BY_ID
from app.data.source_baseline import BASELINE, BaselineDecision
from app.data.taxonomy import TaxonomyError, canonical_code
from app.domain.admission import needs_record
from app.domain.intake import DEFAULT_START, IntakeRecord, load_records, missing_periods
from app.domain.replacement import replacement_problems
from app.jobs.check_data import double_change_reason, unit_review_reason
from app.jobs.intake_check import static_problems, stored_periods, stored_problems
from app.stores.held_loads import HELD, HeldLoadStore
from app.stores.macro import MacroSeriesRow, MacroStore
from app.stores.source_decisions import SourceStore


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


def _replaces(session: Session, series_id: str) -> BaselineDecision | None:
    """The reviewed decision by which this series replaces one that still serves the pair."""
    for b in BASELINE:
        if b.series_id == series_id and b.predecessor is not None:
            old = session.get(MacroSeriesRow, b.predecessor.series_id)
            if old is not None and old.lifecycle == "live":
                return b
    return None


def values_of(session: Session, series_id: str) -> dict[date, float]:
    return {o.period: o.value for o in MacroStore(session).as_of(series_id) if o.value is not None}


def _newly_adjusted(old: MacroSeriesRow | None, new: MacroSeriesRow) -> bool:
    """Whether a seasonally adjusted series replaces an unadjusted one (rules 16 and 29)."""
    return (
        old is not None
        and old.seasonal_adjustment == "Not Seasonally Adjusted"
        and new.seasonal_adjustment.startswith("Seasonally Adjusted")
    )


def _hand_over(session: Session, decision: BaselineDecision) -> None:
    """Record both decisions: the old series is retired and kept, the new one serves (rule 16)."""
    sources, before = SourceStore(session), decision.predecessor
    if before is not None and not sources.history(decision.country, decision.concept):
        sources.decide(
            decision.country,
            decision.concept,
            before.series_id,
            before.source,
            before.effective_from,
            reason=before.reason,
            commit=False,
        )
    sources.decide(
        decision.country,
        decision.concept,
        decision.series_id,
        decision.source,
        decision.effective_from,
        reason=decision.reason,
        status=decision.status,
        commit=False,
    )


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
    if row.frequency.split(",")[0] != rec.frequency:  # FRED adds "End of Quarter" and the like
        problems.append(f"stored as {row.frequency}, the source offers {rec.frequency}")
    if HeldLoadStore(session).latest(series_id, HELD) is not None:
        problems.append("a load of it is held for review")
    # The release check would call it unusable as soon as it went live (rules 3, 22 and 23).
    if (meta := MacroStore(session).get_series(series_id)) is not None:
        reasons = (unit_review_reason(meta), double_change_reason(meta, BY_ID.get(series_id)))
        problems += [reason for reason in reasons if reason]
    concept = SERIES_CONCEPTS.get((row.country, series_id))
    replaces = _replaces(session, series_id)
    old_id = replaces.predecessor.series_id if replaces and replaces.predecessor else None
    rivals = [
        other
        for other in session.scalars(
            select(MacroSeriesRow.id).where(
                MacroSeriesRow.country == row.country, MacroSeriesRow.lifecycle == "live"
            )
        )
        if concept and other != old_id and SERIES_CONCEPTS.get((row.country, other)) == concept
    ]
    if rivals:
        problems.append(f"{', '.join(rivals)} already serves {row.country} {concept} (rule 16)")
    try:
        code = canonical_code(series_id, row.country, row.frequency, row.seasonal_adjustment)
    except TaxonomyError as exc:
        code = None
        problems.append(str(exc))
    holder = session.scalar(select(MacroSeriesRow.id).where(MacroSeriesRow.canonical_code == code))
    if code and holder is not None and holder != old_id:
        problems.append(f"another series holds the code {code}")
    if replaces is not None and old_id is not None:  # apples to apples, fresher, fuller (rule 16)
        problems += replacement_problems(
            values_of(session, old_id),
            values_of(session, series_id),
            replaces.difference,
            adjusted=_newly_adjusted(session.get(MacroSeriesRow, old_id), row),
            starts=replaces.starts,
        )
    if problems:
        return Published(series_id, problems)
    row.lifecycle = "live"
    if replaces is not None:
        session.flush()
        _hand_over(session, replaces)  # frees the canonical code
    row.canonical_code = code
    session.commit()
    return Published(series_id, [], rec)


def missing_in(periods: list[date], first: date, last: date, frequency: str) -> int:
    window = [p for p in periods if max(first, DEFAULT_START) <= p <= last]
    return len(missing_periods(window, frequency))
