"""The gates of rules 36, 41 and 45: every fault that once got through is planted and caught."""

from datetime import date

import pytest

from app.domain.intake import COLUMNS, load_records, save_records
from app.domain.load_checks import LoadHeld, load_problems
from app.jobs import daily_check, doctor_selftest, source_check
from app.jobs.doctor_selftest import OLDER, TODAY, load, points
from app.jobs.probe import summarise
from app.jobs.verify_coverage import differences
from app.stores.held_loads import ACCEPTED, REJECTED, HeldLoadStore
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)


@pytest.mark.parametrize("fault", doctor_selftest.FAULTS)
def test_the_planted_fault_is_caught(fault, db_session):  # noqa: F811
    assert doctor_selftest.FAULTS[fault](db_session)


def _values(session):
    return [v.value for v in MacroStore(session).as_of(OLDER)]


def test_an_accepted_load_is_written_when_the_source_still_agrees(db_session):  # noqa: F811
    load(db_session, OLDER, points())
    scaled = [(p, v * 1000) for p, v in points()]
    with pytest.raises(LoadHeld):
        load(db_session, OLDER, scaled)
    assert HeldLoadStore(db_session).decide(OLDER, ACCEPTED, "the source changed its unit")
    load(db_session, OLDER, scaled)
    assert _values(db_session) == [v for _, v in scaled]
    assert HeldLoadStore(db_session).latest(OLDER, "applied") is not None


def test_accepting_one_load_does_not_accept_a_different_one(db_session):  # noqa: F811
    load(db_session, OLDER, points())
    with pytest.raises(LoadHeld):
        load(db_session, OLDER, [(p, v * 1000) for p, v in points()])
    HeldLoadStore(db_session).decide(OLDER, ACCEPTED, "the source changed its unit")
    with pytest.raises(LoadHeld):
        load(db_session, OLDER, points()[:3])
    assert _values(db_session) == [v for _, v in points()]


def test_a_rejected_load_leaves_the_data_and_is_held_again(db_session):  # noqa: F811
    load(db_session, OLDER, points())
    for _ in range(2):
        with pytest.raises(LoadHeld):
            load(db_session, OLDER, points()[:3])
        assert HeldLoadStore(db_session).decide(OLDER, REJECTED, "the source is broken")
    assert _values(db_session) == [v for _, v in points()]


def test_ordinary_revisions_pass():
    old = dict(points())
    new = {p: v + (0.3 if p.year == 2026 else 0) for p, v in old.items()}
    assert load_problems(new, old, "Monthly", TODAY) == []


def test_a_load_that_asked_for_recent_periods_only_is_not_truncated():
    old, recent = dict(points()), dict(points()[-3:])
    assert load_problems(recent, old, "Monthly", TODAY, since=date(2026, 9, 1)) == []
    assert load_problems(recent, old, "Monthly", TODAY) != []


def test_verify_coverage_accepts_newer_periods_and_not_a_moved_start():
    rec = load_records()["CSD_CORE_CPI"]
    first, last = (date.fromisoformat(d) for d in (rec.offered_first, rec.offered_last))
    assert last < date(2027, 1, 1)
    longer = summarise(points(first, date(2027, 1, 1)), "Monthly")
    held = [p for p, _ in points(first, date(2026, 12, 1))]
    assert differences(rec, longer, held) == []
    assert any("behind the source" in d for d in differences(rec, longer, held[:-3]))
    later = summarise(points(date(2010, 1, 1), last), "Monthly")
    assert any("first" in d for d in differences(rec, later, held))


def test_records_are_rewritten_without_losing_a_row(tmp_path):
    path = tmp_path / "records.csv"
    records = load_records()
    path.write_text(",".join(COLUMNS) + "\r\n", encoding="utf-8", newline="")
    save_records(records, path)
    assert load_records(path) == records


def test_the_daily_check_alerts_once_and_notices_a_missing_refresh(db_session, monkeypatch):  # noqa: F811
    nothing = source_check.SourceCheck([], [], 0, 0)
    monkeypatch.setattr(daily_check.source_check, "run", lambda *_, **__: nothing)
    first = daily_check.run(db_session, TODAY, lambda _s: None)
    second = daily_check.run(db_session, TODAY, lambda _s: None)
    assert len(first.alerts) > 1
    assert second.errors == first.errors and second.alerts == [
        "schedule: refresh-watch",
        "schedule: backup",
    ]
