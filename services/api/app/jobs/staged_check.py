"""What a staged copy holds that the live series does not (rules 6 and 34). Asked before any copy is
deleted, because a deletion cannot be undone once the backups have turned over.

Three things are looked for: periods the live series lacks, current figures that differ, and older
published figures an as-of read of the live series would not return. The last are easy to miss: a
copy can equal the live series today and still be the only record of what was published before.

"Nothing found" is only worth something if the check can find. So every run first compares a series
known to hold an older figure with a damaged version of itself, and stops if it misses any of the
damage. A database without that series cannot be checked, and nothing is deleted from it.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from math import isclose

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.candidates import CANDIDATE_BY_ID, PREFIX
from app.stores.macro import OPEN_END, MacroObservationRow, MacroSeriesRow, Vintage

# Malta's whole-economy labour cost for 2026 Q1: 125.6 until Eurostat's revision of 22 Dec 2026.
CANARY = ("ESTAT_LABOUR_COST_MT", date(2026, 1, 1), 125.6)


class CanaryError(RuntimeError):
    """The check missed something known to be there, so its results cannot be trusted."""


class WouldLoseError(ValueError):
    """Copies hold something no live series has; nothing was deleted."""


@dataclass(frozen=True)
class Lacking:
    """What the copy has and the live series does not."""

    periods: tuple[date, ...] = ()
    current: tuple[date, ...] = ()
    older: tuple[Vintage, ...] = ()

    def __bool__(self) -> bool:
        return bool(self.periods or self.current or self.older)


@dataclass(frozen=True)
class Checked:
    copy_id: str
    live_id: str | None
    lacking: Lacking

    @property
    def safe(self) -> bool:
        return self.live_id is not None and not self.lacking

    def __str__(self) -> str:
        if self.live_id is None:
            return f"{self.copy_id}: HOLD, no live series is named to compare it with"
        if self.safe:
            return f"{self.copy_id}: the live {self.live_id} holds everything"
        found = (
            (len(self.lacking.periods), "periods missing"),
            (len(self.lacking.current), "current figures different"),
            (len(self.lacking.older), "older figures missing"),
        )
        said = ", ".join(f"{n} {what}" for n, what in found if n)
        return f"{self.copy_id}: HOLD, in the live {self.live_id}: {said}"


def _rows(session: Session, series_id: str) -> list[Vintage]:
    return [
        Vintage(r.period, r.realtime_start, r.realtime_end, r.value)
        for r in session.scalars(
            select(MacroObservationRow)
            .where(MacroObservationRow.series_id == series_id)
            .order_by(MacroObservationRow.period, MacroObservationRow.realtime_start)
        )
    ]


def _is_older(row: Vintage) -> bool:
    return row.realtime_end != OPEN_END


def _same(a: float | None, b: float | None) -> bool:
    return a == b or (a is not None and b is not None and isclose(a, b, rel_tol=1e-9))


def compare(copy: Sequence[Vintage], live: Sequence[Vintage]) -> Lacking:
    held: dict[date, list[Vintage]] = {}
    for row in live:
        held.setdefault(row.period, []).append(row)

    def as_of(period: date, day: date) -> float | None:
        rows = held.get(period, [])
        return next((r.value for r in rows if r.realtime_start <= day <= r.realtime_end), None)

    now = {r.period: r.value for r in copy if not _is_older(r) and r.value is not None}
    served = {r.period: r.value for r in live if not _is_older(r) and r.value is not None}
    return Lacking(
        periods=tuple(p for p in now if p not in served),
        current=tuple(p for p, v in now.items() if p in served and not _same(v, served[p])),
        older=tuple(
            r
            for r in copy
            if _is_older(r)
            and not all(
                _same(r.value, as_of(r.period, day)) for day in (r.realtime_start, r.realtime_end)
            )
        ),
    )


def prove(session: Session) -> None:
    """Damage a copy of a known series in all three ways; raise unless each is found."""
    series_id, period, value = CANARY
    rows = _rows(session, series_id)
    if not rows:
        raise CanaryError(f"{series_id} is not stored, so the check cannot be proved here")
    first, last = rows[0].period, rows[-1].period
    damaged = [
        Vintage(r.period, r.realtime_start, r.realtime_end, -1.0 if r.period == last else r.value)
        for r in rows
        if r.realtime_end == OPEN_END and r.period != first
    ]
    found = compare(rows, damaged)
    if first not in found.periods:
        raise CanaryError(f"the check missed a period taken out of {series_id}")
    if last not in found.current:
        raise CanaryError(f"the check missed a figure changed in {series_id}")
    if not any(r.period == period and _same(r.value, value) for r in found.older):
        raise CanaryError(f"the check missed the older figure {value} of {series_id}, {period}")


def live_series_of(session: Session, copy_id: str) -> str | None:
    """The live series a copy repeats when none is named: the one of the same id without the
    staging prefix, else the one its candidate entry is timed against."""
    entry = CANDIDATE_BY_ID.get(copy_id)
    for series_id in (copy_id.removeprefix(PREFIX), entry.serves if entry else ""):
        row = session.get(MacroSeriesRow, series_id) if series_id else None
        if row is not None and row.lifecycle == "live":
            return series_id
    return None


def check(session: Session, copies: Mapping[str, str | None]) -> list[Checked]:
    """Compare each copy with its live series (None: look it up). Proves itself first."""
    prove(session)
    out = []
    for copy_id, named in copies.items():
        copy = session.get(MacroSeriesRow, copy_id)
        if copy is None or copy.lifecycle != "staged":
            raise ValueError(f"{copy_id} is not a staged series")
        live_id = named or live_series_of(session, copy_id)
        if live_id is not None:
            live = session.get(MacroSeriesRow, live_id)
            if live is None or live.lifecycle != "live":
                raise ValueError(f"{live_id} is not a live series")
        lacking = (
            compare(_rows(session, copy_id), _rows(session, live_id)) if live_id else Lacking()
        )
        out.append(Checked(copy_id, live_id, lacking))
    return out


def refuse_loss(
    session: Session, copies: Mapping[str, str | None], accepted: Iterable[str] = ()
) -> None:
    """Raise unless every copy is held in full by its live series, or its loss was accepted."""
    agreed = set(accepted)
    held = [c for c in check(session, copies) if not c.safe and c.copy_id not in agreed]
    if held:
        raise WouldLoseError("; ".join(str(c) for c in held))
