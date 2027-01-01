"""Read the recorded series at their sources, a day's share at a time (rules 28, 36 and 45).

The list of recorded series grows with every load, so a run reads one day's share of it, a
`READ_EVERY`th: the whole list is read in that many days and no supplier is asked for all of its
series at once. A series that differed from its record or from what is stored (`differences`) is
read again once a day on top of the share, at most one share of them a day, so a day's reads never
pass two shares. The run starts
with the series read longest ago, stops inside its own time, and keeps what it found as it goes:
the next run carries on. A run on the same day asks only for what is left of it. Four outcomes
are kept apart, because only the first says anything about the data:

- the source differs from the record or from what is stored: an error until it is read again;
- the source did not answer, or refused: an error about the supplier, never about the series;
- the request budget or the time is spent: no error, the series is first in line next time;
- a series was not read for `UNREAD_DAYS`: an error, so waiting can never hide one.
"""

import json
import math
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from functools import partial
from typing import Any

from sqlalchemy.orm import Session

from app.connectors.base import SourceError
from app.connectors.policy import policy, supplier
from app.connectors.throttle import pauses
from app.domain.intake import load_records
from app.jobs import probe
from app.jobs.intake_check import stored_periods
from app.jobs.verify_coverage import differences
from app.stores.db import patiently
from app.stores.held_loads import HeartbeatRow, beat
from app.stores.jobs import BlockStore

JOB = "source-check"
BUDGET = 90 * 60.0  # seconds; the Windows task is stopped at two hours (schedule-tasks.ps1)
READ_EVERY = 30  # days in which the whole list is read
UNREAD_DAYS = READ_EVERY + 15
SAVE_EVERY = 25


@dataclass(frozen=True)
class SourceCheck:
    lines: list[str]
    errors: list[str]
    read: int
    waiting: int


def known(session: Session) -> dict[str, dict[str, str]]:
    """Per series: when it was last read, since when it has been in line, and what differed."""
    row = session.get(HeartbeatRow, JOB)
    return json.loads(row.detail or "{}") if row else {}


def differing(state: dict[str, dict[str, str]]) -> list[str]:
    return [f"source differs: {i}" for i in sorted(state) if state[i]["why"]]


def in_turn(
    records: dict[str, Any], state: dict[str, dict[str, str]]
) -> list[tuple[str, str | None]]:
    """The series to read, longest unread first. Among those read on the same day the suppliers
    take turns, so that none gets a long burst of requests."""
    places: Counter[tuple[str, str | None]] = Counter()
    order = []
    for series_id in sorted(records, key=lambda i: (state[i]["read"], i)):
        read, source = state[series_id]["read"], probe.source_of(series_id)
        order.append((read, places[(read, source)], series_id, source))
        places[(read, source)] += 1
    return [(series_id, source) for *_, series_id, source in sorted(order, key=lambda o: o[:3])]


def run(
    session: Session,
    today: date,
    client_for: Callable[[str], Any],
    budget: float = BUDGET,
    clock: Callable[[], float] = time.monotonic,
    releasing: frozenset[str] = frozenset(),
) -> SourceCheck:
    """`releasing`: suppliers with a release about now. The probe leaves them to the refresh."""
    started = clock()
    records = load_records()
    before = patiently(session, lambda: known(session))
    new = {"read": "", "since": today.isoformat(), "why": ""}
    state = {i: before.get(i, dict(new)) for i in records}
    refused = set(patiently(session, BlockStore(session).all))  # the owner clears these
    probed = {source for _, source in in_turn(records, state) if source}
    refused |= set(pauses(probed))  # and no call under a notice
    spent: set[str] = set()
    silent: list[str] = []
    lines: list[str] = []
    clients: dict[str, Any] = {}
    read = 0
    asked: Counter[str] = Counter()  # series read per supplier, against its share of a run
    read_today = [e for e in state.values() if e["read"] == today.isoformat()]
    done = sum(not e["why"] for e in read_today)
    again = len(read_today) - done  # re-reads of series that differ
    share = math.ceil(len(records) / READ_EVERY)

    def save() -> None:
        patiently(session, lambda: beat(session, JOB, json.dumps(state)))

    try:
        for series_id, source in in_turn(records, state):
            if clock() - started >= budget:
                break
            rec = records[series_id]
            if source in refused or source in spent:
                continue
            differed = bool(state[series_id]["why"])
            if state[series_id]["read"] == today.isoformat():
                continue
            if (again if differed else done) >= share:
                continue
            if source is not None:
                if source in releasing or asked[supplier(source)] >= policy(source).probe_per_run:
                    continue
                asked[supplier(source)] += 1
            if source is None:
                why, seen = "no probe", ""
            else:
                if source not in clients:
                    clients[source] = client_for(source)
                try:
                    got = probe.probe(series_id, clients[source])
                except SourceError as exc:
                    if getattr(exc, "deferred", False):
                        spent.add(source)
                    elif getattr(clients[source], "refused", False):
                        refused.add(source)
                        if "returned 403" in str(exc):  # rule 28: for every later run too
                            patiently(session, partial(BlockStore(session).block, source, str(exc)))
                    else:
                        silent.append(series_id)
                        done += not differed
                        again += differed
                    lines.append(f"{series_id:<28} NOT READ {exc}")
                    continue
                except ValueError as exc:  # it answered, with nothing usable
                    why, seen = str(exc), ""
                else:
                    stored = patiently(session, partial(stored_periods, session, series_id))
                    why = "; ".join(differences(rec, got, stored))
                    seen = f"{got.first_in_scope}..{got.last}"
            state[series_id] = {"read": today.isoformat(), "since": today.isoformat(), "why": why}
            lines.append(f"{series_id:<28} {f'FAIL {why}' if why else f'ok {seen}'}")
            read += 1
            done += not differed
            again += differed
            if read % SAVE_EVERY == 0:
                save()
    finally:
        for client in clients.values():
            client.close()
    save()
    unread = [
        i
        for i, e in sorted(state.items())
        if (today - date.fromisoformat(e["since"])).days > UNREAD_DAYS
    ]
    errors = [
        *differing(state),
        *(f"source did not answer: {i}" for i in sorted(silent)),
        *(f"source refused: {s}" for s in sorted(refused)),
        *(f"source not read for {UNREAD_DAYS} days: {i}" for i in unread),
    ]
    return SourceCheck(lines, errors, read, max(0, share - done))
