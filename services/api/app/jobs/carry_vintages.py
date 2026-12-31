"""Carry the older published figures of a staged copy into the live series that repeats it (rule 6).

A copy loaded before a revision keeps what the source published then; the live series, loaded after
it, holds only the revised figures and dates them by their first release. An as-of read before the
revision would then return a figure nobody had seen. This moves the closed rows of the copy across
and dates the live figure from the day the revision was seen, as `MacroStore.record_latest` would
have done.

Current figures never change. Every pair is checked before anything is written, and all of them are
written in one transaction. Periods the live series does not serve are left in the copy and counted.
The copy itself is not touched.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import pairwise

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.stores.macro import OPEN_END, MacroObservationRow, MacroSeriesRow


class CarryError(ValueError):
    """The older figures cannot be moved safely; nothing was changed."""


@dataclass(frozen=True)
class Carried:
    copy_id: str
    series_id: str
    carried: int
    already_there: int
    not_served: tuple[date, ...]


def _by_period(session: Session, series_id: str) -> dict[date, list[MacroObservationRow]]:
    out: dict[date, list[MacroObservationRow]] = {}
    for row in session.scalars(
        select(MacroObservationRow)
        .where(MacroObservationRow.series_id == series_id)
        .order_by(MacroObservationRow.period, MacroObservationRow.realtime_start)
    ):
        out.setdefault(row.period, []).append(row)
    return out


def _spans(rows: list[MacroObservationRow]) -> list[tuple[date, date, float | None]]:
    return [(r.realtime_start, r.realtime_end, r.value) for r in rows]


def _plan(
    session: Session, copy_id: str, series_id: str
) -> tuple[Carried, dict[date, list[tuple[date, date, float | None]]]]:
    copy, live = session.get(MacroSeriesRow, copy_id), session.get(MacroSeriesRow, series_id)
    if copy is None or copy.lifecycle != "staged":
        raise CarryError(f"{copy_id} is not a staged series")
    if live is None or live.lifecycle != "live":
        raise CarryError(f"{series_id} is not a live series")
    for what in ("source", "country", "frequency", "units"):
        if getattr(copy, what) != getattr(live, what):
            raise CarryError(f"{copy_id} and {series_id} differ in {what}")
    held = _by_period(session, series_id)
    moves: dict[date, list[tuple[date, date, float | None]]] = {}
    count = there = 0
    not_served = []
    for period, rows in _by_period(session, copy_id).items():
        spans = _spans(rows)
        if len(spans) == 1:
            continue
        for (_, end, _), (start, _, _) in pairwise(spans):
            if start != end + timedelta(days=1):
                raise CarryError(f"{copy_id} {period}: its published dates do not follow on")
        if spans[-1][1] != OPEN_END:
            raise CarryError(f"{copy_id} {period}: has no current figure")
        if period not in held:
            not_served.append(period)
            continue
        have = _spans(held[period])
        if have == spans:
            there += len(spans) - 1
        elif len(have) > 1:
            raise CarryError(f"{series_id} {period}: already has other older figures")
        elif have[0][1:] != spans[-1][1:]:
            raise CarryError(f"{series_id} {period}: its current figure is not the copy's")
        else:
            moves[period] = spans
            count += len(spans) - 1
    return Carried(copy_id, series_id, count, there, tuple(not_served)), moves


def carry(
    session: Session, pairs: Iterable[tuple[str, str]], *, apply: bool = False
) -> list[Carried]:
    """What would move for each (copy, live series) pair; with `apply`, move it."""
    plans = [_plan(session, copy_id, series_id) for copy_id, series_id in pairs]
    if not apply:
        return [done for done, _ in plans]
    try:
        for done, moves in plans:
            held = _by_period(session, done.series_id)
            for period in moves:
                session.delete(held[period][0])
            session.flush()
            session.add_all(
                MacroObservationRow(
                    series_id=done.series_id,
                    period=period,
                    realtime_start=start,
                    realtime_end=end,
                    value=value,
                )
                for period, spans in moves.items()
                for start, end, value in spans
            )
            session.flush()
            row = session.get(MacroSeriesRow, done.series_id)
            if row is None:  # deleted meanwhile
                raise CarryError(f"{done.series_id} is gone")
            row.vintage_rows = session.scalars(
                select(func.count()).where(MacroObservationRow.series_id == done.series_id)
            ).one()
        session.commit()
    except Exception:
        session.rollback()
        raise
    return [done for done, _ in plans]
