"""The refresh timetable page: it must say what the scheduler will do, and a
source counts as contacted only when a run really sent it a request."""

# Fixtures and helpers imported from test_admin_api are used by name.
# ruff: noqa: F811

from collections import Counter
from datetime import UTC, date, datetime, timedelta

from app.connectors.throttle import Throttle
from app.data.candidates import CANDIDATES
from app.jobs import refresh, timetable
from app.jobs.build_calendar import next_period
from app.jobs.ingest_staged import STAGED
from app.schemas.admin import JobStep
from app.stores.held_loads import beat
from app.stores.jobs import BlockStore, JobStore
from app.stores.macro import MacroSeriesRow, MacroStore
from app.stores.taxonomy import EconomicEventRow
from tests.test_admin_api import (  # noqa: F401
    TODAY,
    _run_with,
    app,
    factory_and_app,
    plain,
    scientist,
    store_series,
)

NOW = datetime(2026, 10, 25, 9, 0, tzinfo=UTC)  # September's figures are due (TODAY)


def build(factory, app, now=NOW, today=TODAY):
    with factory() as session:
        return timetable.build(session, app.state.settings, today, now)


def test_the_timetable_is_for_staff_and_carries_the_numbers_the_refresh_runs_on(
    app, scientist, plain
):
    assert plain.get("/v1/admin/timetable").status_code == 403
    body = scientist.get("/v1/admin/timetable").json()
    assert body["data"] == "live" and body["state"] == "never" and body["nextLookAt"] is None
    policy = body["policy"]
    assert policy["lookEveryMinutes"] == refresh.WATCH_TICK.total_seconds() / 60
    assert policy["retryWaitsSeconds"] == list(refresh.RETRY_LADDER)
    assert policy["buttonWaitSeconds"] == app.state.settings.refresh_min_interval_seconds
    # The steps shown are the ones `backoff_gap` applies.
    for tier in policy["tiers"]:
        inside = timedelta(hours=(tier["untilHours"] or 1000) - 0.1)
        assert refresh.backoff_gap(inside, False) == timedelta(minutes=tier["everyMinutes"])
    assert timedelta(hours=policy["overdueEveryHours"]) == refresh.backoff_gap(timedelta(0), True)


def test_the_next_ask_shown_is_when_the_plan_asks(factory_and_app):
    factory, app = factory_and_app
    store_series(factory)  # last period September: due on 22 October
    [fred] = build(factory, app).sources
    assert (fred.source, fred.series, fred.at_next_look) == ("fred", 1, 1)
    assert fred.next_ask_at == NOW
    with factory() as session:
        steps = [refresh.Step("ingest-fred", "fred", ("UNRATE",))]
        refresh.record_attempts(session, steps, NOW)
    soon = NOW + timedelta(minutes=1)
    [fred] = build(factory, app, soon).sources
    assert fred.at_next_look == 0 and fred.next_ask_exact
    with factory() as session:
        settings = app.state.settings
        before = fred.next_ask_at - timedelta(seconds=1)
        assert refresh.plan(session, settings, TODAY, now=before) == []
        assert refresh.plan(session, settings, TODAY, now=fred.next_ask_at)


def test_a_series_not_due_shows_the_day_and_a_blocked_source_shows_no_ask(factory_and_app):
    factory, app = factory_and_app
    store_series(factory)
    today = date(2026, 10, 20)  # due on the 22nd
    now = datetime(2026, 10, 20, 9, 0, tzinfo=UTC)
    [fred] = build(factory, app, now, today).sources
    assert fred.next_ask_at is not None and not fred.next_ask_exact
    day = (fred.next_ask_at.date() - today).days
    assert day > 0 and sum(fred.next_days) == fred.next_days[day] == 1
    with factory() as session:
        BlockStore(session).block("fred", "fred returned 403: forbidden")
    [fred] = build(factory, app).sources
    assert fred.state == "blocked" and "403" in fred.state_reason
    assert fred.next_ask_at is None and fred.at_next_look == 0


def test_the_next_look_follows_the_watchers_own_sleep_and_a_silent_watcher_is_late(
    factory_and_app,
):
    factory, app = factory_and_app
    with factory() as session:
        beat(session, refresh.WATCHER, now=NOW)
    shown = build(factory, app, NOW + timedelta(minutes=5))
    assert shown.state == "waiting" and shown.next_look_at == NOW + refresh.WATCH_TICK
    shown = build(factory, app, NOW + timedelta(hours=2))
    assert shown.state == "late" and shown.next_look_at is None


def test_a_scheduler_started_before_the_series_list_changed_is_called_outdated(factory_and_app):
    factory, app = factory_and_app
    assert not build(factory, app).scheduler_outdated  # none has run
    for detail, outdated in ((refresh.series_list_version(), False), ("older", True), ("", True)):
        with factory() as session:
            beat(session, refresh.WATCHER, detail, now=NOW)
        assert build(factory, app).scheduler_outdated is outdated


def record(factory, at, *steps):
    with factory() as session:
        jobs = JobStore(session)
        run = jobs.start("refresh", "scheduler", at)
        jobs.set_steps(run.id, list(steps))
        jobs.finish(run.id, "succeeded", now=at + timedelta(minutes=5))


def test_a_contact_needs_a_request_and_what_was_not_recorded_is_unknown(factory_and_app):
    factory, app = factory_and_app
    store_series(factory)

    def step(source, status, detail="", **more):
        return JobStep(command="x", source=source, series=1, status=status, detail=detail, **more)

    ended = NOW - timedelta(hours=2)
    record(
        factory,
        NOW - timedelta(hours=3),
        step("fred", "ok", "1 of 1 series loaded", finished_at=ended, requests={"fred": 4}),
        step("staging", "overdue", "staged: 1 of 2 candidates loaded", requests={"oecd": 2}),
    )
    record(
        factory,
        NOW - timedelta(hours=1),
        step("fred", "ok", "0 of 1 series loaded; 1 left for the next run", requests={}),
        step("oecd", "skipped", "blocked after a refusal"),
        step("ecb", "ok", "1 of 1 series loaded"),  # before requests were counted
        step("boc", "failed", "timed out after 1800 s"),
        step("release check", "ok", "1 of 1 on schedule"),
    )
    shown = build(factory, app)
    outcomes = {s.source: s.outcome for s in shown.runs[0].sources}
    assert outcomes == {
        "fred": "not_contacted",
        "oecd": "skipped",
        "ecb": "contacted",
        "boc": "unknown",
    }
    [fred] = shown.sources  # the later run sent nothing: the earlier contact stands
    assert (fred.last_contact_at, fred.last_contact_requests) == (ended, 4)
    assert fred.last_contact_exact


def test_a_command_says_how_many_requests_it_sent_and_the_run_keeps_it(
    factory_and_app, monkeypatch, capsys
):
    from app import cli

    monkeypatch.setattr(cli, "_blocks", lambda _args: 0)
    monkeypatch.setattr(cli, "REQUESTS_SENT", Counter(imf=2, bis=1))
    assert cli.main(["blocks"]) == 0
    assert refresh.REQUESTS_LINE not in capsys.readouterr().out  # only when the refresh asks
    monkeypatch.setenv(refresh.COUNT_ENV, "1")
    cli.main(["blocks"])
    line = capsys.readouterr().out
    step = refresh.Step("ingest-staged", "staging", ())
    result, seen = _run_with(monkeypatch, 0, f"staged: 3 of 3 candidates loaded\n{line}", step)
    assert seen["env"][refresh.COUNT_ENV] == "1"
    assert result.requests == {"imf": 2, "bis": 1} and "requests" not in result.detail
    none, _ = _run_with(monkeypatch, 0, refresh.format_requests({}), step)
    assert none.requests == {}  # known to be none, not unknown

    factory, _app = factory_and_app
    with factory() as session:
        run = JobStore(session).start("refresh", "scheduler", NOW)
    refresh.execute(run.id, factory, [step], lambda *_: result)
    with factory() as session:
        done = JobStore(session).get(run.id)
    assert done is not None
    [kept] = done.steps
    assert kept.requests == {"imf": 2, "bis": 1}
    assert kept.started_at and kept.finished_at and kept.started_at <= kept.finished_at


def test_a_connector_counts_every_request_it_sends():
    import httpx

    from app.connectors.base import REQUESTS_SENT, HttpSource

    class Shop(HttpSource):
        source = "shop"

    answers = iter([503, 200])
    transport = httpx.MockTransport(lambda _r: httpx.Response(next(answers), text="x"))
    with Shop("https://shop.test", transport=transport, sleep=lambda _s: None) as client:
        client.get("/", {})
    assert REQUESTS_SENT["shop"] == 2  # the retry is a request too


def test_staged_candidates_not_loaded_today_are_counted_by_supplier(factory_and_app):
    factory, app = factory_and_app
    candidate = CANDIDATES[0]
    store_series(factory, candidate.id, source=candidate.source)
    with factory() as session:
        row = session.get(MacroSeriesRow, candidate.id)
        assert row is not None
        row.lifecycle, row.ingested_at = STAGED, NOW - timedelta(days=1)
        session.commit()
    staging = build(factory, app).staging
    assert (staging.candidates, staging.loaded_today, staging.to_ask) == (1, 0, 1)
    assert staging.not_loaded == {candidate.source: 1}


def test_a_candidate_that_does_not_load_is_asked_once_a_day_not_at_every_look(factory_and_app):
    """BIS was down from 26 to 29 Dec 2026, and every look asked for all 60 candidates again."""
    factory, app = factory_and_app
    settings, (broken, fine) = app.state.settings, CANDIDATES[:2]
    for candidate, loaded in ((broken, NOW - timedelta(days=3)), (fine, NOW)):
        store_series(factory, candidate.id, source=candidate.source)
        with factory() as session:
            row = session.get(MacroSeriesRow, candidate.id)
            assert row is not None
            row.lifecycle, row.ingested_at = STAGED, loaded
            session.commit()

    def staged(now, force=False):
        with factory() as session:
            steps = refresh.plan(session, settings, now.date(), now=now, force=force)
        return [s for s in steps if s.source == "staging"]

    [step] = staged(NOW)
    assert step.series_ids == (broken.id,)  # not the one already loaded today
    with factory() as session:
        refresh.record_attempts(session, [step], NOW)
    assert staged(NOW + timedelta(minutes=15)) == []  # it failed: not again today
    assert staged(NOW + timedelta(minutes=15), force=True) == []  # nor by the button
    assert build(factory, app, NOW + timedelta(minutes=15)).staging.to_ask == 0
    [step] = staged(NOW + timedelta(days=1))
    assert set(step.series_ids) == {broken.id, fine.id}
    with factory() as session:
        BlockStore(session).block(broken.source, "returned 403")
    assert all(broken.id not in s.series_ids for s in staged(NOW + timedelta(days=1)))


def all_checks(factory, app, now=NOW, today=TODAY):
    with factory() as session:
        return timetable.checks(session, app.state.settings, today, now).checks


def test_every_series_and_trial_source_is_listed_with_its_next_check_the_next_one_first(
    factory_and_app, scientist, plain
):
    factory, app = factory_and_app
    assert plain.get("/v1/admin/timetable/checks").status_code == 403
    assert scientist.get("/v1/admin/timetable/checks").json()["checks"] == []
    store_series(factory)
    candidate = CANDIDATES[0]
    store_series(factory, candidate.id, source=candidate.source)
    with factory() as session:
        row = session.get(MacroSeriesRow, candidate.id)
        assert row is not None
        row.lifecycle, row.ingested_at = STAGED, NOW - timedelta(days=1)
        session.commit()
    found = {c.series_id: c for c in all_checks(factory, app)}
    due, trial = found["UNRATE"], found[candidate.id]
    assert (due.why, due.next_check_at, due.staged) == ("retry", NOW, False)
    assert (trial.why, trial.next_check_at, trial.staged) == ("daily", NOW, True)
    assert trial.serves == candidate.serves
    with factory() as session:
        steps = refresh.plan(session, app.state.settings, TODAY, now=NOW)
        refresh.record_attempts(session, steps, NOW)
    after = NOW + timedelta(minutes=1)
    shown = all_checks(factory, app, after)
    assert [c.series_id for c in shown] == ["UNRATE", candidate.id]
    assert shown[0].next_check_at == NOW + refresh.FAST_GAP and shown[0].last_asked_at == NOW
    tomorrow = datetime(TODAY.year, TODAY.month, TODAY.day, tzinfo=UTC) + timedelta(days=1)
    assert shown[1].next_check_at == tomorrow  # asked today: not again
    with factory() as session:
        BlockStore(session).block("fred", "fred returned 403: forbidden")
    [stopped] = [c for c in all_checks(factory, app, after) if c.series_id == "UNRATE"]
    assert (stopped.why, stopped.next_check_at) == ("stopped", None)
    assert "403" in stopped.why_detail


def test_a_calendar_day_before_the_period_has_ended_is_not_shown_as_a_release(factory_and_app):
    factory, app = factory_and_app
    store_series(factory)
    with factory() as session:
        last = MacroStore(session).last_period("UNRATE")
        assert last is not None
        period = next_period(last, "Monthly")
        session.add(
            EconomicEventRow(
                series_id="UNRATE",
                period=period,
                release_date=period + timedelta(days=5),
                status="scheduled",
            )
        )
        session.commit()
    [check] = all_checks(factory, app)
    assert check.release_date is None and check.release_at is None


def scheduled(session, period, day):
    session.add(
        EconomicEventRow(series_id="UNRATE", period=period, release_date=day, status="scheduled")
    )


def test_a_week_ending_figure_due_within_the_next_week_shows_its_day(factory_and_app):
    factory, app = factory_and_app
    store_series(factory)
    with factory() as session:
        row = session.get(MacroSeriesRow, "UNRATE")
        row.frequency, row.last_period = "Weekly, Ending Friday", date(2026, 10, 16)
        scheduled(session, date(2026, 10, 23), date(2026, 10, 29))
        session.commit()
    [check] = all_checks(factory, app)
    assert check.release_date == date(2026, 10, 29)


def test_a_publisher_notice_is_the_same_on_the_timetable_and_the_calendar(
    factory_and_app, scientist, monkeypatch
):
    factory, app = factory_and_app
    store_series(factory)
    with factory() as session:
        period = next_period(MacroStore(session).last_period("UNRATE"), "Monthly")
        scheduled(session, period, date(2026, 11, 6))
        session.commit()
    notice = {"fred": (datetime(2026, 11, 9, tzinfo=UTC).timestamp(), "offline until Monday")}
    monkeypatch.setattr(Throttle, "paused", lambda _self: notice)
    [check] = all_checks(factory, app)
    params = {"from": "2026-11-06", "to": "2026-11-06"}
    [event] = scientist.get("/v1/macro/calendar", params=params).json()
    assert check.release_note == event["scheduleNote"] == "Publisher notice: offline until Monday"
