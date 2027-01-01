"""Rules 28 and 35: a scheduler may tick every 15 minutes, but a series is asked of its source only
as often as it can have changed, and two ticks never run a refresh at once."""

# Fixtures and helpers imported from test_admin_api are used by name.
# ruff: noqa: F811

import contextlib
from datetime import UTC, date, datetime, timedelta

from app.domain.freshness import Freshness
from app.jobs import refresh
from app.stores.jobs import JobStore, RefreshAttemptRow
from app.stores.macro import MacroStore
from tests.test_admin_api import TODAY, app, factory_and_app, store_series  # noqa: F401
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

NOW = datetime(2026, 10, 25, 9, 0, tzinfo=UTC)  # September's figures are due (TODAY)


def ids(steps):
    return [i for s in steps for i in s.series_ids]


def plan_at(factory, settings, now, today=TODAY, force=False):
    with factory() as session:
        return refresh.plan(session, settings, today, now=now, force=force)


def asked(factory, steps, now):
    with factory() as session:
        refresh.record_attempts(session, steps, now)


def test_the_wait_grows_from_15_minutes_to_an_hour_to_three_hours_and_a_day_once_overdue():
    gap = refresh.backoff_gap
    assert gap(timedelta(0), False) == timedelta(minutes=15)
    assert gap(timedelta(hours=1, minutes=59), False) == timedelta(minutes=15)
    assert gap(timedelta(hours=2), False) == timedelta(hours=1)
    assert gap(timedelta(hours=5, minutes=59), False) == timedelta(hours=1)
    assert gap(timedelta(hours=6), False) == timedelta(hours=3)
    assert gap(timedelta(days=3), True) == timedelta(hours=24)  # overdue: once a day


def test_a_due_series_is_asked_every_15_minutes_not_on_every_tick(factory_and_app):
    factory, app = factory_and_app
    store_series(factory)  # last period September: due on 22 October
    settings = app.state.settings
    first = plan_at(factory, settings, NOW)
    assert ids(first) == ["UNRATE"]  # due: nothing recorded yet
    asked(factory, first, NOW)
    assert plan_at(factory, settings, NOW + timedelta(minutes=14)) == []  # too soon
    assert ids(plan_at(factory, settings, NOW + timedelta(minutes=15))) == ["UNRATE"]


def test_later_in_the_day_the_wait_is_an_hour_and_then_three(factory_and_app):
    factory, app = factory_and_app
    store_series(factory)  # last period September: due on 22 October
    settings = app.state.settings
    asked(factory, plan_at(factory, settings, NOW), NOW)  # first asked at 09:00
    t = NOW + timedelta(hours=3)  # the 15-minute window is over
    asked(factory, plan_at(factory, settings, t), t)
    assert plan_at(factory, settings, t + timedelta(minutes=59)) == []
    assert ids(plan_at(factory, settings, t + timedelta(hours=1)))
    t = NOW + timedelta(hours=7)  # past six hours: every three hours, at 15:00, 18:00, 21:00
    asked(factory, plan_at(factory, settings, t), t)
    assert plan_at(factory, settings, NOW + timedelta(hours=8, minutes=59)) == []
    assert ids(plan_at(factory, settings, NOW + timedelta(hours=9)))


def test_waits_end_on_the_clock_so_series_asked_at_odd_minutes_are_asked_together():
    """Each series counted from its own last ask, and 15 runs on 29 Dec 2026 started at 15
    different minutes."""
    slot = refresh.next_slot
    odd = [datetime(2026, 12, 29, 18, m, s, tzinfo=UTC) for m, s in ((8, 54), (31, 54), (53, 20))]
    assert {slot(t, refresh.LATE_GAP) for t in odd} == {datetime(2026, 12, 29, 21, 0, tzinfo=UTC)}
    assert {slot(t, refresh.MID_GAP) for t in odd} == {datetime(2026, 12, 29, 19, 0, tzinfo=UTC)}
    assert {slot(t, refresh.OVERDUE_GAP) for t in odd} == {datetime(2026, 12, 30, 6, 0, tzinfo=UTC)}
    assert [slot(t, refresh.FAST_GAP).minute for t in odd] == [15, 45, 0]
    exact = datetime(2026, 12, 29, 21, 0, tzinfo=UTC)
    assert slot(exact, refresh.LATE_GAP) == exact + refresh.LATE_GAP  # never the same slot twice


def test_a_series_is_asked_from_the_calendars_day_and_then_daily_until_its_usual_lag():
    """Eurostat published on 17 December what the refresh would first have asked for on the 31st:
    a published day without an hour was not used."""
    usual = Freshness("ok", date(2026, 12, 31), 30, 0, "")
    last, day = date(2026, 10, 1), date(2026, 12, 17)

    def ask(now, tried=None):
        return refresh.next_ask(usual, tried, last, now.date(), now, day)

    before = ask(datetime(2026, 12, 16, 9, 0, tzinfo=UTC))
    assert (before.due, before.at) == (False, datetime(2026, 12, 17, tzinfo=UTC))
    first = datetime(2026, 12, 17, 0, 0, tzinfo=UTC)
    assert ask(first).due
    tried = RefreshAttemptRow(series_id="X", episode=last.isoformat(), first_attempt_at=first)
    tried.last_attempt_at = first + timedelta(hours=9)
    assert ask(first + timedelta(hours=10), tried).at == first + timedelta(hours=12)
    tried.last_attempt_at = first + timedelta(hours=24)  # a day without it: once a day from here
    assert ask(first + timedelta(hours=25), tried).at == first + timedelta(hours=30)
    tried.last_attempt_at = first + timedelta(hours=30)
    assert ask(first + timedelta(hours=31), tried).at == first + timedelta(hours=54)


def test_an_overdue_series_is_asked_once_a_day_and_the_button_asks_anyway(factory_and_app):
    factory, app = factory_and_app
    store_series(factory)  # last period September: due on 22 October
    settings = app.state.settings
    late = date(2026, 12, 25)  # September's figures are long overdue
    steps = plan_at(factory, settings, NOW, today=late)
    assert ids(steps) == ["UNRATE"]
    asked(factory, steps, NOW)
    assert plan_at(factory, settings, NOW + timedelta(hours=20), today=late) == []
    assert ids(plan_at(factory, settings, NOW + timedelta(hours=21), today=late))  # 06:00 UTC
    # the panel's button ignores the wait
    assert ids(plan_at(factory, settings, NOW + timedelta(minutes=1), today=late, force=True))


def test_a_new_period_starts_a_new_back_off(factory_and_app):
    factory, app = factory_and_app
    store_series(factory)  # last period September: due on 22 October
    settings = app.state.settings
    asked(factory, plan_at(factory, settings, NOW), NOW)
    assert plan_at(factory, settings, NOW + timedelta(minutes=1)) == []
    with factory() as session:
        MacroStore(session).delete_series("UNRATE")  # a shorter load would be held
    store_series(factory, last_month=8)  # August arrives: a different episode
    assert ids(plan_at(factory, settings, NOW + timedelta(minutes=1), today=date(2026, 9, 25)))


def test_a_discontinued_or_held_series_is_never_asked_automatically(factory_and_app, monkeypatch):
    factory, app = factory_and_app
    store_series(factory)  # last period September: due on 22 October
    settings = app.state.settings

    real = refresh.macro_status

    def held(*args, **kwargs):
        status = real(*args, **kwargs)
        return status.__class__(**{**status.__dict__, "freshness": _review(status.freshness)})

    def _review(fresh):
        return fresh.__class__(
            status="review",
            next_due=fresh.next_due,
            typical_lag_days=fresh.typical_lag_days,
            days_overdue=fresh.days_overdue,
            reason="held for review",
        )

    monkeypatch.setattr(refresh, "macro_status", held)
    assert plan_at(factory, settings, NOW) == []
    assert ids(plan_at(factory, settings, NOW, force=True)) == ["UNRATE"]


def test_two_ticks_never_run_a_refresh_at_once_and_a_dead_lock_is_replaced(tmp_path):
    lock = tmp_path / ".refresh.lock"
    with refresh.single_instance(lock, 3600) as first:
        assert first is True
        with refresh.single_instance(lock, 3600) as second:
            assert second is False  # another tick holds it
        assert lock.exists()  # and the loser did not remove it
    assert not lock.exists()
    lock.write_text("123")  # a run that died long ago
    old = lock.stat().st_mtime - 7200
    import os

    os.utime(lock, (old, old))
    with refresh.single_instance(lock, 3600) as taken:
        assert taken is True


def test_a_tick_with_nothing_due_starts_no_run(db_session, monkeypatch, capsys):
    from contextlib import contextmanager

    from app import cli

    monkeypatch.setattr(cli, "upgrade_to_head", lambda _engine: None)
    monkeypatch.setattr(cli, "get_engine", lambda: None)

    @contextmanager
    def scope():
        yield db_session

    monkeypatch.setattr(cli, "session_scope", scope)
    monkeypatch.setattr(refresh, "plan", lambda *_a, **_k: [])
    assert cli.main(["refresh"]) == 0
    assert "nothing due" in capsys.readouterr().out
    assert JobStore(db_session).running(timedelta(hours=1)) is None
    from sqlalchemy import func, select

    from app.stores.jobs import JobRunRow

    assert db_session.scalar(select(func.count()).select_from(JobRunRow)) == 0


def test_a_blocked_supplier_stops_its_ingest_command_and_the_owner_can_clear_it(
    db_session, monkeypatch, capsys
):
    from app import cli
    from app.stores.jobs import BlockStore

    BlockStore(db_session).block("fred", "fred returned 403: forbidden")

    @contextlib.contextmanager
    def scope():
        yield db_session

    monkeypatch.setattr(cli, "session_scope", scope)
    monkeypatch.setattr(cli, "upgrade_to_head", lambda *_: None)
    monkeypatch.setattr(cli, "get_engine", lambda: None)
    assert cli.main(["ingest-fred", "UNRATE"]) == 2  # rule 28: not called until cleared
    assert "blocked after a refusal" in capsys.readouterr().err
    assert cli.main(["blocks"]) == 0 and "fred: fred returned 403" in capsys.readouterr().out
    assert cli.main(["clear-block", "fred"]) == 0
    assert cli.main(["clear-block", "fred"]) == 1  # nothing left to clear


def test_the_weekly_positioning_reports_are_refreshed_too(factory_and_app):
    """They were loaded by hand only, and stood five weeks old on 25 Dec 2026."""
    from app.connectors.cftc import CotReport
    from app.stores.positioning import PositioningStore

    factory, app = factory_and_app
    settings = app.state.settings
    counts = dict.fromkeys(CotReport.__dataclass_fields__, 10)
    with factory() as session:
        weeks = [date(2026, 9, 1) + timedelta(weeks=i) for i in range(6)]  # to 6 October
        PositioningStore(session).upsert(
            CotReport(
                **counts
                | {
                    "contract_code": "088691",
                    "market_name": "GOLD",
                    "report_date": w,
                    "release_date": w + timedelta(days=3),
                }
            )
            for w in weeks
        )
    first = plan_at(factory, settings, NOW)
    [step] = [s for s in first if s.source == "cftc"]
    assert (step.command, step.series_ids) == ("ingest-cftc", ("XAUUSD",))  # not the unloaded ones
    asked(factory, first, NOW)
    soon = plan_at(factory, settings, NOW + timedelta(hours=2))
    assert "cftc" not in {s.source for s in soon}
    later = plan_at(factory, settings, NOW + timedelta(hours=25))
    assert "cftc" in {s.source for s in later}


def test_an_estimated_day_is_looked_for_a_week_early_and_then_once_a_day():
    """Singapore's and Sweden's November figures were out days before the estimate made from
    assumed release dates, and nothing had asked for them (1 Jan 2027)."""
    usual = Freshness("ok", date(2027, 1, 4), 64, 0, "")
    last, day = date(2026, 10, 1), date(2027, 1, 4)
    look = refresh.early_look("singstat", date(2026, 11, 1), "Monthly", day)
    assert look == date(2026, 12, 28)

    def ask(now, tried=None):
        return refresh.next_ask(usual, tried, last, now.date(), now, day, look)

    before = ask(datetime(2026, 12, 27, 9, 0, tzinfo=UTC))
    assert (before.due, before.at) == (False, datetime(2026, 12, 28, tzinfo=UTC))
    first = datetime(2026, 12, 28, 0, 0, tzinfo=UTC)
    assert (ask(first).due, ask(first).why) == (True, "daily")
    tried = RefreshAttemptRow(series_id="X", episode=last.isoformat(), first_attempt_at=first)
    tried.last_attempt_at = first
    assert ask(first + timedelta(hours=1), tried).at == first + timedelta(hours=6)


def test_no_early_look_before_the_period_has_ended_or_at_a_tightly_limited_supplier():
    look = refresh.early_look
    assert look("scb", date(2026, 12, 1), "Monthly", date(2027, 1, 4)) == date(2027, 1, 1)
    assert look("oecd", date(2026, 11, 1), "Monthly", date(2027, 1, 4)) is None
