"""The one gate every request passes, shared by all programs (rule 28).

The refresh's lanes, the race, the daily probe, the panel's button and a load by hand run in
separate processes. Each pacing only itself could together break a supplier's limit, so they book
their requests here: a small SQLite file whose write lock makes the booking atomic. It also keeps
why a supplier is resting:

- 429: nobody asks before the supplier's `Retry-After`;
- failing again and again: rest, twice as long each time, up to six hours;
- 403: nobody asks until the owner clears it;
- a notice the owner recorded (an outage, a holiday, a postponement): nobody asks before its date.

The same file records every request sent: what was asked, the answer and the command that asked,
kept `LOG_KEPT` so that repeats, retries and any saving can be counted.
"""

import os
import sqlite3
import sys
import time
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

from app.connectors.policy import DAY, policy, supplier

FILE_ENV = "QUFIN_THROTTLE_FILE"
RUN_ENV = "QUFIN_RUN_ID"  # the refresh run a command is a step of
FILE = Path(__file__).resolve().parents[2] / ".supplier_requests.db"
FAILS_BEFORE_REST = 5  # requests in a row that failed after their own retries
FIRST_REST, LONGEST_REST = 300.0, 6 * 3600.0
AFTER_429 = 10.0  # when the supplier gives no Retry-After; the ladder of rule 35 waits longer
LONGEST_BOOKING = 600.0  # a slot further off than this is left for a later run
LOG_KEPT = 30 * DAY


class Logged(NamedTuple):
    """One request, as recorded. `run` is blank outside a refresh; `took` is in seconds."""

    at: float
    source: str
    what: str
    status: int  # 0: no answer
    command: str
    pid: int
    run: str
    took: float | None


class RestingError(Exception):
    """No request may go now; `until` is when one may (None: the owner must clear it)."""

    def __init__(self, why: str, until: float | None) -> None:
        super().__init__(why)
        self.until = until


class Throttle:
    def __init__(self, path: Path | None = None, clock: Callable[[], float] = time.time) -> None:
        self.path = path or Path(os.environ.get(FILE_ENV) or FILE)
        self._clock = clock

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=60, isolation_level=None)
        try:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS asked (source TEXT, at REAL)")
            db.execute("CREATE INDEX IF NOT EXISTS ix_asked ON asked (source, at)")
            db.execute(
                "CREATE TABLE IF NOT EXISTS resting (source TEXT PRIMARY KEY, until REAL,"
                " failures INTEGER NOT NULL DEFAULT 0, refused TEXT)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS notice (source TEXT PRIMARY KEY, until REAL,"
                " reason TEXT NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS request_log (at REAL, source TEXT, what TEXT,"
                " status INTEGER, command TEXT, pid INTEGER, run TEXT, took REAL)"
            )
            db.execute("CREATE INDEX IF NOT EXISTS ix_request_log ON request_log (at)")
            yield db
            db.execute("COMMIT")
        finally:
            db.close()  # an unfinished booking is rolled back

    def _state(self, db: sqlite3.Connection, name: str) -> tuple[float, int, str | None]:
        row = db.execute(
            "SELECT until, failures, refused FROM resting WHERE source = ?", (name,)
        ).fetchone()
        return (row[0] or 0.0, row[1], row[2]) if row else (0.0, 0, None)

    def book(self, source: str, gap: float, urgent: bool) -> float:
        """Book the next request. Returns the seconds to wait before sending it."""
        name, rules = supplier(source), policy(source)
        with self._db() as db:
            now = self._clock()
            until, _, refused = self._state(db, name)
            noted = db.execute(
                "SELECT until, reason FROM notice WHERE source = ? AND until > ?", (name, now)
            ).fetchone()
            if noted:
                raise RestingError(f"{name} is {paused_text(*noted)}", noted[0])
            if refused:
                raise RestingError(
                    f"{name} refused ({refused[:80]}); the owner must clear it", None
                )
            if until > now:
                raise RestingError(f"{name} is resting after failures or a 429", until)
            last = db.execute("SELECT MAX(at) FROM asked WHERE source = ?", (name,)).fetchone()[0]
            slot = max(now, (last or 0.0) + gap)
            for size, window in rules.windows:
                allowed = size if urgent else max(1, int(size * (1 - rules.reserve)))
                times = db.execute(
                    "SELECT at FROM asked WHERE source = ? AND at > ? ORDER BY at DESC LIMIT ?",
                    (name, slot - window, allowed),
                ).fetchall()
                if len(times) >= allowed:
                    slot = max(slot, times[-1][0] + window)
            if slot - now > LONGEST_BOOKING:
                raise RestingError(f"{name}'s request budget is spent", slot)
            db.execute("INSERT INTO asked VALUES (?, ?)", (name, slot))
            db.execute("DELETE FROM asked WHERE source = ? AND at < ?", (name, now - DAY))
            return slot - now

    def sent(self, source: str, what: str, run: str | None = None) -> int:
        """Record a request as it goes. Status 0 stays when no answer comes."""
        command = next((a for a in sys.argv[1:] if not a.startswith("-")), Path(sys.argv[0]).stem)
        with self._db() as db:
            now = self._clock()
            db.execute("DELETE FROM request_log WHERE at < ?", (now - LOG_KEPT,))
            run = os.environ.get(RUN_ENV, "") if run is None else run
            row = db.execute(
                "INSERT INTO request_log VALUES (?, ?, ?, 0, ?, ?, ?, NULL)",
                (now, supplier(source), what[:300], command, os.getpid(), run),
            )
            return row.lastrowid or 0

    def answered(self, row: int, status: int) -> None:
        with self._db() as db:
            db.execute(
                "UPDATE request_log SET status = ?, took = ? - at WHERE rowid = ?",
                (status, self._clock(), row),
            )

    def log(self, since: float = 0.0, run: str | None = None) -> list[Logged]:
        """The requests since a time, or of one refresh run, oldest first."""
        with self._db() as db:
            rows = db.execute(
                "SELECT * FROM request_log WHERE at >= ? AND (? IS NULL OR run = ?)"
                " ORDER BY at, rowid",
                (since, run, run),
            )
            return [Logged(*row) for row in rows.fetchall()]

    def _set(self, name: str, db: sqlite3.Connection, until, failures, refused) -> None:
        db.execute(
            "INSERT OR REPLACE INTO resting VALUES (?, ?, ?, ?)", (name, until, failures, refused)
        )

    def succeeded(self, source: str) -> None:
        name = supplier(source)
        with self._db() as db:
            if self._state(db, name)[1]:
                self._set(name, db, 0.0, 0, self._state(db, name)[2])

    def failed(self, source: str) -> None:
        """A request that failed for a passing reason, after its own retries."""
        name = supplier(source)
        with self._db() as db:
            until, failures, refused = self._state(db, name)
            failures += 1
            if failures >= FAILS_BEFORE_REST:
                rest = min(LONGEST_REST, FIRST_REST * 2 ** (failures - FAILS_BEFORE_REST))
                until = max(until, self._clock() + rest)
            self._set(name, db, until, failures, refused)

    def told_to_wait(self, source: str, seconds: float | None) -> None:
        name = supplier(source)
        with self._db() as db:
            until, failures, refused = self._state(db, name)
            until = max(until, self._clock() + max(seconds or 0.0, AFTER_429))
            self._set(name, db, until, failures, refused)

    def refuse(self, source: str, why: str) -> None:
        name = supplier(source)
        with self._db() as db:
            until, failures, refused = self._state(db, name)
            self._set(name, db, until, failures, refused or why[:200])

    def refusals(self) -> dict[str, str]:
        with self._db() as db:
            rows = db.execute("SELECT source, refused FROM resting WHERE refused IS NOT NULL")
            return dict(rows.fetchall())

    def clear(self, source: str) -> bool:
        with self._db() as db:
            return (
                db.execute("DELETE FROM resting WHERE source = ?", (supplier(source),)).rowcount > 0
            )

    def pause(self, source: str, reason: str, until: float) -> None:
        with self._db() as db:
            db.execute(
                "INSERT OR REPLACE INTO notice VALUES (?, ?, ?)",
                (supplier(source), until, reason[:200]),
            )

    def resume(self, source: str) -> bool:
        with self._db() as db:
            done = db.execute("DELETE FROM notice WHERE source = ?", (supplier(source),))
            return done.rowcount > 0

    def paused(self) -> dict[str, tuple[float, str]]:
        """The notices still in force: supplier to (until, reason)."""
        with self._db() as db:
            rows = db.execute(
                "SELECT source, until, reason FROM notice WHERE until > ?", (self._clock(),)
            )
            return {name: (until, reason) for name, until, reason in rows.fetchall()}

    def today(self) -> dict[str, tuple[int, float, str | None]]:
        """Per supplier: requests in the last day, resting until, refusal."""
        with self._db() as db:
            since = self._clock() - DAY
            asked = dict(
                db.execute(
                    "SELECT source, COUNT(*) FROM asked WHERE at > ? GROUP BY source", (since,)
                ).fetchall()
            )
            rest = {
                s: (u or 0.0, r)
                for s, u, r in db.execute("SELECT source, until, refused FROM resting")
            }
        return {s: (asked.get(s, 0), *rest.get(s, (0.0, None))) for s in {*asked, *rest}}


def paused_text(until: float, reason: str) -> str:
    return f"paused until {datetime.fromtimestamp(until, UTC):%d %b %H:%M} UTC: {reason}"


def pauses(sources: Iterable[str]) -> dict[str, str]:
    """Those of `sources` under a notice, each with its sentence."""
    noted = Throttle().paused()
    return {s: paused_text(*noted[supplier(s)]) for s in sources if supplier(s) in noted}
