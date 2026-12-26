"""Plant every known fault in a throwaway database and demand that each is caught (rules 36, 44).

Continuous integration has no copy of the data, so this is how it runs the doctor: a gate that
stops catching its fault fails the build. A new kind of failure adds its fault here (rule 44).
"""

import tempfile
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.data.macro_catalog import BY_ID
from app.domain.admission import admission_problems
from app.domain.intake import (
    IntakeRecord,
    legacy_intact,
    load_legacy,
    load_records,
    record_problems,
)
from app.domain.load_checks import LoadHeld
from app.jobs import doctor
from app.jobs.intake_check import stored_problems
from app.jobs.publish import publish
from app.stores.db import create_all, make_engine
from app.stores.held_loads import HeldLoadStore, beat
from app.stores.macro import MacroStore, SeriesMeta

TODAY = date(2026, 12, 23)
OLDER, NEW = "UNRATE", "CSD_CORE_CPI"  # one exempt series and one with an intake record
Points = list[tuple[date, float]]


def _months(first: date, last: date) -> list[date]:
    out, n = [], first.year * 12 + first.month - 1
    while (d := date(n // 12, n % 12 + 1, 1)) <= last:
        out.append(d)
        n += 1
    return out


def points(first: date = date(2020, 1, 1), last: date = date(2026, 11, 1)) -> Points:
    return [(d, 100.0 + (i * 7) % 11) for i, d in enumerate(_months(first, last))]


def load(session: Session, series_id: str, values: Points) -> None:
    entry = BY_ID[series_id]
    meta = SeriesMeta(
        id=series_id,
        source=entry.source,
        title=series_id,
        units="Percent",
        frequency="Monthly",
        seasonal_adjustment=("Not " if series_id == NEW else "") + "Seasonally Adjusted",
        country=entry.country,
        dimension=entry.dimension,
        last_updated=None,
        cycle=entry.cycle,
    )
    MacroStore(session).record_latest(meta, values, lambda p: p + timedelta(days=40), TODAY)


def _reports(session: Session, check: str) -> bool:
    return any(f.check == check for f in doctor.run(session, TODAY).findings)


def _held(session: Session, values: Points, kind: str) -> bool:
    """The load is refused, the stored data is unchanged and the doctor reports it."""
    load(session, OLDER, points())
    before = [(v.period, v.value) for v in MacroStore(session).as_of(OLDER)]
    try:
        load(session, OLDER, values)
    except LoadHeld:
        row = HeldLoadStore(session).open()[0]
        after = [(v.period, v.value) for v in MacroStore(session).as_of(OLDER)]
        return kind in row.kinds and before == after and _reports(session, "held load")
    return False


def _sql(statement: str, check: str) -> Callable[[Session], bool]:
    def fault(session: Session) -> bool:
        load(session, OLDER, points())
        session.execute(text(statement))
        session.commit()
        return _reports(session, check)

    return fault


def _record(**changes: str) -> Callable[[Session], bool]:
    def fault(_session: Session) -> bool:
        rec: IntakeRecord = load_records()[NEW]
        sound = record_problems(rec, True, TODAY) == []
        return sound and record_problems(replace(rec, **changes), True, TODAY) != []

    return fault


def _new_series_values() -> Points:
    rec = load_records()[NEW]
    return points(date.fromisoformat(rec.offered_first), date.fromisoformat(rec.offered_last))


def _hole_without_reason(session: Session) -> bool:
    load(session, "INDPRO", points())
    clean = not _reports(session, "unexplained hole")
    session.execute(text("DELETE FROM macro_observations WHERE period = '2022-03-01'"))
    session.commit()
    return clean and _reports(session, "unexplained hole")


def _served_before_publish(session: Session) -> bool:
    load(session, NEW, _new_series_values())
    store = MacroStore(session)
    hidden = store.lifecycle_of(NEW) == "staged" and not store.list_series()
    done = publish(session, NEW, TODAY)
    return hidden and not done.problems and store.lifecycle_of(NEW) == "live"


def _published_truncated(session: Session) -> bool:
    rec = replace(load_records()[NEW], held_first="", held_last="")
    load(session, NEW, points(date(2015, 1, 1), date.fromisoformat(rec.offered_last)))
    done = publish(session, NEW, TODAY, {NEW: rec})
    return bool(done.problems) and MacroStore(session).lifecycle_of(NEW) == "staged"


def _zeros_for_no_figure(session: Session) -> bool:
    """A publisher writes 0 where it has no value: the check must ask about it."""
    load(session, "INDPRO", points())
    clean = not _reports(session, "unexplained zeros")
    session.execute(text("UPDATE macro_observations SET value = 0 WHERE period < '2020-07-01'"))
    session.commit()
    return clean and _reports(session, "unexplained zeros")


def _values_withdrawn(session: Session) -> bool:
    """The source blanks figures it had published, as FRED did to three energy prices."""
    load(session, "INDPRO", points())
    clean = not _reports(session, "values withdrawn")
    span = {"a": "2021-01-01", "b": "2023-06-01"}
    for statement in (
        "UPDATE macro_observations SET realtime_end = '2026-09-15' "
        "WHERE period BETWEEN :a AND :b AND realtime_end = '9999-12-31'",
        "INSERT INTO macro_observations (series_id, period, realtime_start, realtime_end, value) "
        "SELECT series_id, period, '2026-09-16', '9999-12-31', NULL FROM macro_observations "
        "WHERE period BETWEEN :a AND :b AND realtime_end = '2026-09-15'",
    ):
        session.execute(text(statement), span)
    session.commit()
    return clean and _reports(session, "values withdrawn")


def _hole_after_publish(session: Session) -> bool:
    load(session, NEW, _new_series_values())
    session.execute(
        text("DELETE FROM macro_observations WHERE series_id = :s AND period = '2020-03-01'"),
        {"s": NEW},
    )
    session.commit()
    return bool(stored_problems(session, {NEW: load_records()[NEW]}))


def _routine_update_flagged(session: Session) -> bool:
    """A fault of the gate itself: the next month's figure must not raise an alarm."""
    values = _new_series_values()
    load(session, NEW, values)
    nxt = values[-1][0].replace(day=28) + timedelta(days=5)
    if nxt.replace(day=1) <= TODAY:
        load(session, NEW, [*values, (nxt.replace(day=1), 103.0)])
    return stored_problems(session, {NEW: load_records()[NEW]}) == []


def _exempt_list_edited(_session: Session) -> bool:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "list.txt"
        path.write_text("\n".join([*load_legacy(), NEW]), encoding="utf-8")
        return legacy_intact() and not legacy_intact(path)


def _silent_job(session: Session) -> bool:
    beat(session, "refresh", now=datetime.now(UTC) - timedelta(days=3))
    return _reports(session, "schedule")


FAULTS: dict[str, Callable[[Session], bool]] = {
    "orphaned vintage": _sql(
        "INSERT INTO macro_observations VALUES "
        "('GONE', '2026-01-01', '2026-02-01', '9999-12-31', 1.0)",
        "orphaned vintages",
    ),
    "value not finite": _sql(
        "UPDATE macro_observations SET value = 1e301 WHERE period = '2026-01-01'",
        "non-finite values",
    ),
    "vintage dates reversed": _sql(
        "UPDATE macro_observations SET realtime_end = '2000-01-01' WHERE period = '2026-01-01'",
        "vintage dates",
    ),
    "wrong canonical code": _sql("UPDATE macro_series SET canonical_code = 'X'", "canonical code"),
    "load returns 3 periods": lambda s: _held(s, points()[:3], "coverage"),
    "load lost its early history": lambda s: _held(s, points()[30:], "coverage"),
    "values multiplied by 1,000": lambda s: _held(s, [(p, v * 1000) for p, v in points()], "unit"),
    "new base year": lambda s: _held(s, [(p, v * 1.08) for p, v in points()], "rebase"),
    "only the new value has another unit": lambda s: _held(
        s, [*points(), (date(2026, 12, 1), 105000.0)], "outlier"
    ),
    "period in the future": lambda s: _held(
        s, [*points(), (date(2031, 1, 1), 101.0)], "future period"
    ),
    "quarterly data labelled monthly": lambda s: _held(
        s, [(p, v) for p, v in points() if p.month % 3 == 2], "frequency"
    ),
    "new series without a record": lambda _s: bool(admission_problems(NEW, TODAY, {})),
    "exempt list edited": _exempt_list_edited,
    "the same search three times": _record(older_search="a table => nothing older there | " * 3),
    "searches with no result": _record(older_search="table one => x | table two => x | page => x"),
    "vague reason for a hole": _record(missing_periods="4", missing_reason="unknown"),
    "vague reason for a late start": _record(late_reason="not available"),
    "record dated in the future": _record(date_checked="2030-01-01"),
    "checks answered with x": _record(latest_check="x", one_source="x", breaks="x"),
    "new series served before its checks": _served_before_publish,
    "truncated series published": _published_truncated,
    "hole after publication": _hole_after_publish,
    "hole with no reason": _hole_without_reason,
    "zeros that mean no figure": _zeros_for_no_figure,
    "published values withdrawn": _values_withdrawn,
    "routine update raises an alarm": _routine_update_flagged,
    "scheduled job gone quiet": _silent_job,
}


def run() -> list[str]:
    """The faults that were not caught."""
    missed = []
    for name, caught in FAULTS.items():
        engine = make_engine("sqlite://")
        create_all(engine)
        with Session(engine, expire_on_commit=False) as session:
            if not caught(session):
                missed.append(name)
        engine.dispose()
    return missed
