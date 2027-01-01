"""Which is first with a US labour or price figure: the BLS API or FRED.

From the minute of a release both are asked every `EVERY` for the new period of the same series,
so neither is timed by how often the refresh happens to look. Only the seconds are kept: no figure
is stored or shown, and which source serves a series changes only as rule 38 says.

Limits (rule 28): the BLS takes all its series in one request, so a release is at most 90 of its
500 a day; FRED is asked once a series, at most 18 a minute of 120. A refusal blocks the supplier.
"""

import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.connectors.base import SourceError
from app.connectors.throttle import pauses
from app.data.candidates import CANDIDATES
from app.stores.db import as_utc, patiently
from app.stores.held_loads import HeartbeatRow, beat
from app.stores.jobs import BlockStore
from app.stores.taxonomy import EconomicEventRow

JOB = "race"
EVERY = timedelta(seconds=20)
FOR = timedelta(minutes=30)
KEPT = 300
SIDES = ("bls", "fred")
# FRED series id -> the BLS API's id for the same figure.
RIVALS = {c.serves: c.key for c in CANDIDATES if c.source == "bls" and c.serves}

Latest = Callable[[list[str]], dict[str, date]]  # FRED ids -> newest period at one source


@dataclass(frozen=True)
class Entry:
    series_id: str  # FRED's
    period: date
    due: datetime

    def key(self) -> str:
        return f"{self.period}|{self.series_id}"


def due(session: Session, now: datetime) -> dict[datetime, list[Entry]]:
    """The releases to race now, by their moment: released or not, one side having the figure says
    nothing about the other."""
    rows = session.scalars(
        select(EconomicEventRow).where(
            EconomicEventRow.series_id.in_(RIVALS),
            EconomicEventRow.release_at.is_not(None),
            EconomicEventRow.release_at <= now,
            EconomicEventRow.release_at > now - FOR,
        )
    )
    found: dict[datetime, list[Entry]] = {}
    for row in rows:
        if row.release_at is not None:
            at = as_utc(row.release_at)
            found.setdefault(at, []).append(Entry(row.series_id, row.period, at))
    return found


def results(session: Session) -> dict[str, dict]:
    row = session.get(HeartbeatRow, JOB)
    return json.loads(row.detail or "{}") if row else {}


def _keep(factory: sessionmaker[Session], entry: Entry, side: str, seconds: int) -> None:
    with factory() as session:

        def write() -> None:
            held = results(session)
            held.setdefault(entry.key(), {"due": entry.due.isoformat()})[side] = seconds
            newest = dict(sorted(held.items())[-KEPT:])
            beat(session, JOB, json.dumps(newest))

        patiently(session, write)


def run(
    factory: sessionmaker[Session],
    entries: list[Entry],
    sources: dict[str, Latest],
    *,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    sleep: Callable[[float], None] = time.sleep,
    say: Callable[[str], object] = print,
) -> None:
    """Ask until each source has every figure, the window closes or the source refuses."""
    with factory() as session:
        held = results(session)
        blocked = set(BlockStore(session).all()) | set(pauses(sources))
    waiting = {
        side: {e.series_id: e for e in entries if side not in held.get(e.key(), {})}
        for side in sources
        if side not in blocked
    }
    ends = max(e.due for e in entries) + FOR
    while any(waiting.values()) and clock() < ends:
        began = clock()
        for side, wanted in waiting.items():
            if not wanted:
                continue
            try:
                newest = sources[side](sorted(wanted))
            except SourceError as exc:
                say(f"race: {side} {str(exc)[:200]}")
                if "returned 403" in str(exc) or "returned 429" in str(exc):
                    if "returned 403" in str(exc):
                        with factory() as session:
                            BlockStore(session).block(side, str(exc))
                    wanted.clear()  # rule 28: not asked again in this race
                continue
            for series_id, period in newest.items():
                entry = wanted.get(series_id)
                if entry is None or period < entry.period:
                    continue
                seconds = round((clock() - entry.due).total_seconds())
                _keep(factory, wanted.pop(series_id), side, seconds)
                say(f"race: {side} had {series_id} {seconds} s after release")
        if any(waiting.values()):
            sleep(max(0.0, (EVERY - (clock() - began)).total_seconds()))


def report(session: Session) -> str:
    held = results(session)
    if not held:
        return "No race has run yet."

    def shown(item: dict, side: str) -> str:
        return f"{item[side]} s" if side in item else "not seen"

    lines = [f"{'release (UTC)':<17} {'series':<12} {'BLS API':>9} {'FRED':>9}"]
    for key, item in sorted(held.items()):
        when = datetime.fromisoformat(item["due"]).strftime("%d %b %y %H:%M")
        lines.append(
            f"{when:<17} {key.split('|')[1]:<12} {shown(item, 'bls'):>9} {shown(item, 'fred'):>9}"
        )
    return "\n".join(lines)
