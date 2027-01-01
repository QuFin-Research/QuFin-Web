"""The figures as they arrive, for pages that are open and for the measure of how late they were."""

from collections.abc import Iterable
from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.stores.db import as_utc
from app.stores.macro import OPEN_END, ArrivalRow, MacroObservationRow, MacroSeriesRow
from app.stores.taxonomy import EconomicEventRow

Key = tuple[str, date]  # series, period


def latest_id(session: Session) -> int:
    return session.scalar(select(func.max(ArrivalRow.id))) or 0


def after(
    session: Session, last_id: int, limit: int = 500
) -> list[tuple[ArrivalRow, datetime | None]]:
    """Arrivals newer than `last_id`, oldest first, each with its release's confirmed moment.
    Only of served series: a source on trial is timed, never shown (rule 38)."""
    rows = session.execute(
        select(ArrivalRow, EconomicEventRow.release_at)
        .join(MacroSeriesRow, MacroSeriesRow.id == ArrivalRow.series_id)
        .outerjoin(
            EconomicEventRow,
            (EconomicEventRow.series_id == ArrivalRow.series_id)
            & (EconomicEventRow.period == ArrivalRow.period),
        )
        .where(ArrivalRow.id > last_id, MacroSeriesRow.lifecycle == "live")
        .order_by(ArrivalRow.id)
        .limit(limit)
    ).all()
    return [(row, at) for row, at in rows]


def first_seen(session: Session, series_ids: Iterable[str]) -> dict[Key, datetime]:
    rows = session.execute(
        select(ArrivalRow.series_id, ArrivalRow.period, func.min(ArrivalRow.first_observed_at))
        .where(ArrivalRow.series_id.in_(set(series_ids)))
        .group_by(ArrivalRow.series_id, ArrivalRow.period)
    )
    return {(series_id, period): as_utc(at) for series_id, period, at in rows}


def brought(session: Session, run_id: str, source: str) -> int:
    """New and revised figures of served series that a run has had from one supplier."""
    query = (
        select(func.count())
        .select_from(ArrivalRow)
        .join(MacroSeriesRow, MacroSeriesRow.id == ArrivalRow.series_id)
        .where(
            ArrivalRow.run == run_id,
            ArrivalRow.source == source,
            MacroSeriesRow.lifecycle == "live",
        )
    )
    return session.scalar(query) or 0


def of_run(session: Session, run_id: str) -> list[ArrivalRow]:
    """The new and revised figures of served series that a run brought."""
    query = (
        select(ArrivalRow)
        .join(MacroSeriesRow, MacroSeriesRow.id == ArrivalRow.series_id)
        .where(ArrivalRow.run == run_id, MacroSeriesRow.lifecycle == "live")
        .order_by(ArrivalRow.series_id, ArrivalRow.period, ArrivalRow.id)
    )
    return list(session.scalars(query))


def held_now(
    session: Session, series_ids: Iterable[str]
) -> list[tuple[str, str, date | None, float | None]]:
    """Each served series with its title, newest period and that period's value."""
    query = (
        select(
            MacroSeriesRow.id,
            MacroSeriesRow.title,
            MacroSeriesRow.last_period,
            MacroObservationRow.value,
        )
        .outerjoin(
            MacroObservationRow,
            (MacroObservationRow.series_id == MacroSeriesRow.id)
            & (MacroObservationRow.period == MacroSeriesRow.last_period)
            & (MacroObservationRow.realtime_end == OPEN_END),
        )
        .where(MacroSeriesRow.id.in_(set(series_ids)), MacroSeriesRow.lifecycle == "live")
        .order_by(MacroSeriesRow.id)
    )
    return [(i, title, period, value) for i, title, period, value in session.execute(query)]


def delay_seconds(seen: datetime | None, due: datetime | None) -> int | None:
    """Seconds between the publisher's confirmed time and the figure reaching QuFin. None without
    both, and for a figure seen before its time, which says the time on record was wrong."""
    if seen is None or due is None:
        return None
    seconds = (as_utc(seen) - as_utc(due)).total_seconds()
    return round(seconds) if seconds >= 0 else None
