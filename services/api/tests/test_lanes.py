"""The acceptance test of the release design: a supplier that hangs for ever must not delay a US
release, and a release that does not arrive is reported without anyone asking."""

# Fixtures and helpers imported from the other test modules are used by name.
# ruff: noqa: F811

import threading
from datetime import UTC, date, datetime, timedelta

from app.jobs import lanes, refresh, watchdog
from app.stores.jobs import JobStore
from app.stores.macro import ArrivalRow, MacroSeriesRow, MacroStore, SeriesMeta
from app.stores.taxonomy import EconomicEventRow
from tests.test_admin_api import TODAY, app, factory_and_app, store_series  # noqa: F401

NOW = datetime(2026, 10, 25, 13, 30, tzinfo=UTC)


def ok(step, _timeout):
    return refresh.StepResult("ok", "loaded")


def step(source, *ids):
    return refresh.Step(f"ingest-{source}", source, ids)


def test_a_supplier_that_hangs_for_ever_does_not_delay_a_us_release(factory_and_app, monkeypatch):
    factory, app = factory_and_app
    release, hang, done = threading.Event(), threading.Event(), []
    monkeypatch.setattr(refresh, "record_attempts", lambda *a, **k: None)
    monkeypatch.setattr(refresh, "upcoming_releases", lambda *a: {"UNRATE": NOW})
    monkeypatch.setattr(
        refresh, "plan", lambda *a, **k: [step("abs", "AUS_X"), step("fred", "UNRATE")]
    )

    def executor(s, _timeout):
        if s.source == "abs":
            hang.wait(30)
        else:
            done.append(s.series_ids)
            release.set()
        return refresh.StepResult("ok", "loaded")

    running = lanes.Lanes(factory, app.state.settings, executor)
    assert set(running.tick(TODAY, NOW)) == {("fred", True), ("abs", False)}
    assert release.wait(5) and done == [("UNRATE",)]
    if thread := running.running.get(("fred", True)):
        thread.join(5)
    # The next tick asks the US again while Australia still hangs, and does not ask it twice.
    release.clear()
    assert running.tick(TODAY, NOW + timedelta(minutes=2)) == [("fred", True)]
    assert release.wait(5) and len(done) == 2
    hang.set()
    running.join(5)


def test_a_retry_wait_holds_only_its_own_lane(factory_and_app, monkeypatch):
    factory, app = factory_and_app
    waiting, loaded = threading.Event(), threading.Event()
    monkeypatch.setattr(refresh, "record_attempts", lambda *a, **k: None)
    monkeypatch.setattr(refresh, "plan", lambda *a, **k: [step("abs", "A"), step("fred", "B")])

    def executor(s, _timeout):
        if s.source == "abs":
            return refresh.StepResult("failed", "abs request failed: ConnectError")
        loaded.set()
        return refresh.StepResult("ok", "loaded")

    running = lanes.Lanes(factory, app.state.settings, executor, sleep=lambda _s: waiting.wait(120))
    running.tick(TODAY, NOW)
    assert loaded.wait(30)  # far sooner than the other lane lets go
    waiting.set()
    running.join(5)


def test_the_release_check_runs_after_the_lanes_and_once(factory_and_app, monkeypatch):
    factory, app = factory_and_app
    checks = []
    monkeypatch.setattr(refresh, "record_attempts", lambda *a, **k: None)
    monkeypatch.setattr(refresh, "plan", lambda *a, **k: [step("fred", "B")])
    running = lanes.Lanes(factory, app.state.settings, ok, after=lambda: checks.append(1))
    running.tick(TODAY, NOW)
    running.join(5)
    monkeypatch.setattr(refresh, "plan", lambda *a, **k: [])
    running.tick(TODAY, NOW)
    running.tick(TODAY, NOW)
    running.join(5)
    assert checks == [1]


def test_a_supplier_the_button_is_asking_is_left_to_it(factory_and_app, monkeypatch):
    factory, app = factory_and_app
    monkeypatch.setattr(refresh, "record_attempts", lambda *a, **k: None)
    monkeypatch.setattr(refresh, "plan", lambda *a, **k: [step("abs", "A"), step("fred", "B")])
    with factory() as session:
        jobs = JobStore(session)
        run = jobs.start(refresh.JOB, "admin@example.com", NOW)
        jobs.set_steps(run.id, refresh.summarize_steps([step("fred", "B")]))
    running = lanes.Lanes(factory, app.state.settings, ok)
    assert running.tick(TODAY, NOW) == [("abs", False)]
    running.join(5)


def meta():
    return SeriesMeta(
        id="UNRATE",
        source="fred",
        title="Unemployment",
        units="Percent",
        frequency="Monthly",
        seasonal_adjustment="SA",
        country="US",
        dimension="LABOR",
        last_updated=NOW,
        release_name="Employment Situation",
    )


def test_a_missing_us_release_is_paged_after_two_minutes_and_only_once(factory_and_app):
    factory, _app = factory_and_app
    store_series(factory)  # holds up to September
    with factory() as session:
        session.query(EconomicEventRow).delete()
        series = session.get(MacroSeriesRow, "UNRATE")
        series.release_name = "Employment Situation"
        session.add(
            EconomicEventRow(
                series_id="UNRATE",
                period=date(2026, 10, 1),
                release_date=NOW.date(),
                release_at=NOW,
                status="scheduled",
            )
        )
        session.commit()
        assert watchdog.newly_late(session, NOW + timedelta(minutes=1)) == []
        [page] = watchdog.newly_late(session, NOW + timedelta(minutes=3))
        assert "Employment Situation" in page and "tier A" in page
        assert watchdog.newly_late(session, NOW + timedelta(minutes=5)) == []
        series.last_period = date(2026, 10, 1)
        session.commit()
        assert watchdog.late(session, NOW + timedelta(minutes=6)) == []


def test_a_new_figure_is_noted_to_the_second_and_history_is_not(factory_and_app):
    factory, _app = factory_and_app
    with factory() as session:
        store = MacroStore(session)
        first = [(date(2026, 8, 1), 4.0), (date(2026, 9, 1), 4.1)]
        store.record_latest(meta(), first, lambda p: p + timedelta(days=35), TODAY)
        assert session.query(ArrivalRow).count() == 0  # the first load says nothing about speed
        before = datetime.now(UTC)
        later = [*first, (date(2026, 10, 1), 4.2)]
        store.record_latest(meta(), later, lambda p: p + timedelta(days=35), TODAY)
        store.record_latest(meta(), later, lambda p: p + timedelta(days=35), TODAY)
        [seen] = session.query(ArrivalRow).all()
        assert (seen.period, seen.value) == (date(2026, 10, 1), 4.2)
        assert seen.first_observed_at.replace(tzinfo=UTC) >= before.replace(microsecond=0)


def test_a_press_gives_up_on_one_supplier_and_finishes_the_others(factory_and_app):
    factory, _app = factory_and_app
    steps = [step("abs", "A"), step("abs", "A2"), step("fred", "B"), step("imf", "C")]
    with factory() as session:
        run = JobStore(session).start(refresh.JOB, "admin@example.com", NOW)
    calls = []

    def executor(s, _timeout):
        calls.append(s.series_ids[0])
        if s.source == "abs":
            return refresh.StepResult("failed", "abs request failed: ConnectError")
        return refresh.StepResult("ok", "loaded")

    lanes.execute_by_supplier(
        run.id,
        factory,
        steps,
        executor,
        60,
        skip={"imf": "resting until 10:00 UTC after failures"},
        last_success={"abs": datetime(2026, 12, 31, 14, 2, tzinfo=UTC)},
        sleep=lambda _s: None,
    )
    with factory() as session:
        done = JobStore(session).get(run.id)
    assert sorted(calls) == ["A", "A", "A", "B"]  # three tries, then A2 is not asked; imf neither
    assert [s.status for s in done.steps] == ["degraded", "skipped", "ok", "skipped"]
    assert done.status == "failed" and done.error == (
        "1 of 3 suppliers refreshed; abs failed (last success 31 Dec 14:02 UTC); "
        "imf skipped (resting until 10:00 UTC after failures)"
    )
