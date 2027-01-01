"""Admin and data-scientist views: roles, coverage, scorecard freshness, and the refresh button."""

# Fixtures imported from conftest and test_macro_api are used by name.

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.orm import Session, sessionmaker

from app.core.clock import today as today_dependency
from app.core.config import Settings
from app.jobs import admin_status, check_data, refresh
from app.main import create_app
from app.stores.db import create_all, get_session, make_engine
from app.stores.held_loads import HeartbeatRow
from app.stores.jobs import BlockStore, JobStore
from app.stores.macro import MacroStore, SeriesMeta, Vintage
from tests.conftest import PASSWORD

TODAY = date(2026, 10, 25)  # September's figures are due (the usual lag is 20 days)
OPEN = date(9999, 12, 31)
ADMIN, SCIENTIST, PLAIN = "boss@example.com", "ds@example.com", "trader@example.com"


class Recorder:
    """Stands in for the ingest commands: no network, no subprocess."""

    def __init__(self, status="ok"):
        self.status = status
        self.calls: list[tuple[str, tuple[str, ...]]] = []

    def __call__(self, step, _timeout):
        self.calls.append((step.command, step.series_ids))
        return refresh.StepResult(self.status, "1 of 1 on schedule")


@pytest.fixture
def factory_and_app(tmp_path):
    # A file, not "sqlite://": the refresh loads suppliers in threads, and threads sharing the one
    # connection of an in-memory database crash the interpreter.
    engine = make_engine(f"sqlite:///{(tmp_path / 'admin.db').as_posix()}")
    create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)

    def session_override() -> Iterator[Session]:
        with factory() as session:
            yield session

    settings = Settings(
        _env_file=None,
        auto_migrate=False,
        admin_emails=f" {ADMIN.upper()} ",  # case and spaces do not matter
        data_scientist_emails=SCIENTIST,
        fred_api_key=SecretStr("test"),
        refresh_min_interval_seconds=600,
    )
    application = create_app(settings)
    application.dependency_overrides[get_session] = session_override
    application.dependency_overrides[today_dependency] = lambda: TODAY
    application.state.refresh_inline = True
    application.state.refresh_executor = Recorder()
    application.state.refresh_sleep = lambda _seconds: None  # rule 35: no real waiting in tests
    return factory, application


@pytest.fixture
def app(factory_and_app):
    return factory_and_app[1]


def signed_in(app, email):
    client = TestClient(app)
    client.__enter__()
    res = client.post("/v1/auth/sign-up", json={"email": email, "password": PASSWORD})
    assert res.status_code == 201, res.text
    return client


@pytest.fixture
def admin(app):
    return signed_in(app, ADMIN)


@pytest.fixture
def scientist(app):
    return signed_in(app, SCIENTIST)


@pytest.fixture
def plain(app):
    return signed_in(app, PLAIN)


def store_series(factory, series_id="UNRATE", frequency="Monthly", last_month=9, source="fred"):
    with factory() as session:
        MacroStore(session).replace_series(
            SeriesMeta(
                id=series_id,
                source=source,
                title=f"{series_id} (test)",
                units="Percent",
                frequency=frequency,
                seasonal_adjustment="Seasonally Adjusted",
                country="US",
                dimension="labour",
                last_updated=None,
                cycle="lagging",
            ),
            [
                Vintage(date(2026, m, 1), date(2026, m, 1) + timedelta(days=20), OPEN, 4.0 + m / 10)
                for m in range(1, last_month + 1)
            ],
        )
        session.commit()


# --- roles -----------------------------------------------------------------------------------


def test_the_server_decides_the_role_from_its_settings(admin, scientist, plain):
    assert admin.get("/v1/auth/me").json()["role"] == "admin"
    assert scientist.get("/v1/auth/me").json()["role"] == "data_scientist"
    assert plain.get("/v1/auth/me").json()["role"] == "user"


def test_a_sign_up_cannot_ask_for_a_role(app):
    with TestClient(app) as client:
        res = client.post(
            "/v1/auth/sign-up",
            json={"email": "x@example.com", "password": PASSWORD, "role": "admin"},
        )
    assert res.status_code == 422


def test_admin_emails_are_split_and_lowercased():
    s = Settings(_env_file=None, admin_emails="A@x.com, b@x.com ,")
    assert s.admin_emails == ["a@x.com", "b@x.com"]
    assert Settings(_env_file=None).admin_emails == []  # nobody by default


@pytest.mark.parametrize("path", ["/v1/admin/status", "/v1/admin/coverage", "/v1/admin/jobs"])
def test_the_admin_views_need_a_staff_role(app, plain, path):
    with TestClient(app) as anonymous:
        assert anonymous.get(path).status_code == 401
    assert plain.get(path).status_code == 403


def test_only_an_admin_may_start_a_refresh(scientist, plain, admin):
    assert plain.post("/v1/admin/jobs/refresh", json={}).status_code == 403
    assert scientist.post("/v1/admin/jobs/refresh", json={}).status_code == 403
    assert admin.post("/v1/admin/jobs/refresh", json={}).status_code == 202


def test_a_refresh_needs_a_json_body(admin):
    res = admin.post(
        "/v1/admin/jobs/refresh", content="x=1", headers={"Content-Type": "text/plain"}
    )
    assert res.status_code == 422


# --- coverage and status ---------------------------------------------------------------------


def test_coverage_reports_countries_and_indicators_missing(scientist):
    body = scientist.get("/v1/admin/coverage").json()
    h = body["headline"]
    assert h["countries"] == 87 and h["countriesWithGaps"] == 87  # nothing stored in the test
    assert h["have"] == 0 and h["applicable"] == h["unusable"] + h["gap"] + h["notPublished"]
    assert h["coveragePct"] == 0
    gaps = [row["gap"] for row in body["byIndicator"]]
    assert gaps == sorted(gaps, reverse=True) and len(gaps) == body["globalIndicators"] >= 31
    assert {row["timing"] for row in body["byIndicator"]} == {"leading", "coincident", "lagging"}
    assert all(row["topic"] for row in body["byIndicator"])
    countries = body["byCountry"]
    assert len(countries) == 87 and sum(c["main"] for c in countries) == 20
    keys = {row["concept"] for row in body["byIndicator"]}
    for c in countries:  # the page builds every count from these lists
        listed = [*c["missing"], *c["late"], *c["notPublished"]]
        assert len(listed) == len(set(listed)) and set(listed) <= keys
        assert c["have"] + len(listed) == len(keys)
        assert (c["gap"], c["unusable"]) == (len(c["missing"]), len(c["late"]))
    assert sum(gaps) == h["gap"] == sum(c["gap"] for c in countries)


def test_the_page_does_not_compare_every_series_with_every_other(scientist, monkeypatch):
    def slow(*_args, **_kwargs):
        raise AssertionError("this takes a minute on the real data")

    monkeypatch.setattr(check_data, "find_duplicates", slow)
    assert scientist.get("/v1/admin/coverage").status_code == 200
    assert scientist.get("/v1/admin/status").status_code == 200


def test_coverage_counts_a_stored_series_as_held(factory_and_app, scientist):
    store_series(factory_and_app[0])
    h = scientist.get("/v1/admin/coverage").json()["headline"]
    assert h["have"] == 1 and h["applicable"] == (
        h["have"] + h["unusable"] + h["gap"] + h["notPublished"]
    )


def test_coverage_names_every_late_series_and_why(factory_and_app, scientist):
    store_series(factory_and_app[0])
    body = scientist.get("/v1/admin/coverage").json()
    late = {s["seriesId"]: s for s in body["lateSeries"]}
    missing = next(s for s in late.values() if s["reason"] == "Not ingested")
    assert missing["status"] == "overdue" and missing["country"] and missing["lastPeriod"] == ""
    # the Overdue and Sources tabs show the same count
    assert sum(s["late"] for s in body["sourceHealth"]) == len(late)
    assert sum(s["series"] for s in body["sourceHealth"]) == len(late) + 1


def test_status_says_the_scorecard_is_stale_when_nothing_is_stored(scientist):
    body = scientist.get("/v1/admin/status").json()
    assert body["scorecard"]["state"] == "stale"
    assert body["lastRun"] is None and body["running"] is False
    assert body["nextRefreshAllowedAt"] is None
    assert body["coverage"]["applicable"] > 0


def test_scorecard_is_updated_when_every_scored_series_is_current(factory_and_app):
    store_series(factory_and_app[0])
    with factory_and_app[0]() as session:
        now = datetime(2026, 10, 20, tzinfo=UTC)
        status = admin_status.scorecard_status(session, TODAY, None, now)
    assert status.state == "updated" and status.overdue_series == []
    assert status.latest_period == date(2026, 9, 1) and status.scored_series == 1


def test_scorecard_is_partial_then_stale_as_scored_series_go_overdue(factory_and_app):
    factory = factory_and_app[0]
    store_series(factory, "UNRATE")
    store_series(factory, "GDPC1", frequency="Quarterly", last_month=1)  # three quarters behind
    now = datetime.now(UTC)
    with factory() as session:
        status = admin_status.scorecard_status(session, TODAY, None, now)
    assert status.state == "partial" and status.usable_series == 1
    assert status.overdue_series == ["GDPC1"]
    store_series(factory, "INDPRO", last_month=2)  # eight months behind
    with factory() as session:
        status = admin_status.scorecard_status(session, TODAY, None, now)
    assert status.state == "stale" and len(status.overdue_series) == 2  # most are overdue


def test_scorecard_is_stale_when_no_data_has_been_loaded_for_a_week(factory_and_app):
    store_series(factory_and_app[0])
    with factory_and_app[0]() as session:
        later = datetime.now(UTC) + timedelta(days=9)
        status = admin_status.scorecard_status(session, TODAY, None, later)
    assert status.state == "stale" and "9 days" in status.reason


# --- the refresh button ----------------------------------------------------------------------


def test_a_refresh_runs_only_the_due_series_one_command_per_source(factory_and_app, admin, app):
    store_series(factory_and_app[0])  # last period September, due on 22 October
    with factory_and_app[0]() as session:
        settings = app.state.settings
        assert refresh.plan(session, settings, date(2026, 10, 20)) == []  # not due yet
    res = admin.post("/v1/admin/jobs/refresh", json={})
    assert res.status_code == 202
    run = admin.get(f"/v1/admin/jobs/{res.json()['id']}").json()
    assert run["status"] == "succeeded" and run["requestedBy"] == ADMIN
    # One command per source, then the one release check that ends the run (rule 2).
    assert app.state.refresh_executor.calls == [("ingest-fred", ("UNRATE",)), ("check-data", ())]
    assert [(s["source"], s["series"], s["status"]) for s in run["steps"]] == [
        ("fred", 1, "ok"),
        ("release check", 0, "ok"),
    ]


def test_a_finished_refresh_from_the_button_leaves_a_heartbeat(factory_and_app, admin, app):
    """The daily check must see it (rule 36); a refresh that broke off part way does not count."""
    factory = factory_and_app[0]
    store_series(factory)

    def crash(_step, _timeout):
        raise RuntimeError("the server stopped")

    works, app.state.refresh_executor = app.state.refresh_executor, crash
    app.state.settings.refresh_min_interval_seconds = 0
    assert admin.post("/v1/admin/jobs/refresh", json={}).status_code == 202
    with factory() as session:
        assert session.get(HeartbeatRow, refresh.HEARTBEAT) is None
    app.state.refresh_executor = works
    assert admin.post("/v1/admin/jobs/refresh", json={}).status_code == 202
    with factory() as session:
        assert session.get(HeartbeatRow, refresh.HEARTBEAT) is not None


def test_a_source_without_its_key_is_skipped_and_said_so(factory_and_app):
    factory, application = factory_and_app
    application.state.settings.fred_api_key = None
    store_series(factory)
    with factory() as session:
        [step] = refresh.plan(session, application.state.settings, TODAY)
    assert step.skip_reason == "no FRED API key configured"


def test_a_failed_step_fails_the_run_and_the_panel_can_say_which(factory_and_app, admin, app):
    app.state.refresh_executor = Recorder("failed")
    store_series(factory_and_app[0])
    run = admin.post("/v1/admin/jobs/refresh", json={}).json()
    assert run["status"] == "failed" and run["error"].startswith(
        "0 of 1 suppliers refreshed; fred failed (last success "
    )
    assert run["steps"][0]["status"] == "failed"
    status = admin.get("/v1/admin/status").json()
    assert status["lastRun"]["status"] == "failed"
    assert "The last refresh failed" in status["scorecard"]["reason"]


def test_overdue_after_a_refresh_is_a_finished_run_not_a_failure(factory_and_app, admin, app):
    app.state.refresh_executor = Recorder("overdue")
    store_series(factory_and_app[0])
    run = admin.post("/v1/admin/jobs/refresh", json={}).json()
    assert run["status"] == "succeeded" and run["steps"][0]["status"] == "overdue"
    assert run["steps"][-1]["source"] == "release check"


def test_a_second_refresh_is_refused_while_one_runs_and_soon_after(factory_and_app, admin):
    factory = factory_and_app[0]
    with factory() as session:
        JobStore(session).start("refresh", "someone@example.com")
    res = admin.post("/v1/admin/jobs/refresh", json={})
    assert res.status_code == 409
    with factory() as session:  # finish it: the interval now applies
        JobStore(session).finish(JobStore(session).recent(1)[0].id, "succeeded")
    res = admin.post("/v1/admin/jobs/refresh", json={})
    assert res.status_code == 429 and int(res.headers["Retry-After"]) > 0
    assert admin.get("/v1/admin/status").json()["nextRefreshAllowedAt"] is not None


def test_a_run_that_never_finished_is_marked_interrupted(factory_and_app):
    with factory_and_app[0]() as session:
        jobs = JobStore(session)
        old = datetime.now(UTC) - timedelta(hours=3)
        jobs.start("refresh", "x@example.com", now=old)
        assert jobs.running(timedelta(hours=2)) is None
        assert jobs.recent(1)[0].status == "interrupted"


def test_executing_a_run_records_progress_even_if_the_executor_raises(factory_and_app):
    factory = factory_and_app[0]
    store_series(factory)
    with factory() as session:
        steps = refresh.plan(session, factory_and_app[1].state.settings, TODAY)
        run = JobStore(session).start("refresh", "x@example.com")

    def broken(_step, _timeout):
        raise RuntimeError("boom")

    refresh.execute(run.id, factory, steps, broken)
    with factory() as session:
        done = JobStore(session).get(run.id)
    assert done.status == "failed" and "boom" in (done.error or "")


# --- rule 35: the retry ladder -----------------------------------------------------------------


class Scripted:
    """An executor that answers each call from a list, then repeats the last answer."""

    def __init__(self, *answers):
        self.answers, self.calls = list(answers), 0

    def __call__(self, step, _timeout):
        self.calls += 1
        return self.answers[min(self.calls - 1, len(self.answers) - 1)]


def _run(factory, app, executor, **kwargs):
    with factory() as session:
        steps = refresh.plan(session, app.state.settings, TODAY)
        run = JobStore(session).start("refresh", "x@example.com")
    waits: list[float] = []
    refresh.execute(run.id, factory, steps, executor, sleep=waits.append, **kwargs)
    with factory() as session:
        return JobStore(session).get(run.id), waits


def test_the_ladder_waits_15s_60s_5m_15m_1h_with_up_to_20_percent_jitter():
    import random

    rng = random.Random(7)  # noqa: S311  (reproducible test data)
    for rung, base in enumerate(refresh.RETRY_LADDER):
        waits = [refresh.ladder_wait(rung, rng) for _ in range(200)]
        assert min(waits) >= base * 0.8 and max(waits) <= base * 1.2
        assert max(waits) - min(waits) > base * 0.2  # it does vary
    assert refresh.RETRY_LADDER == (15, 60, 300, 900, 3600)


def test_a_transient_failure_is_retried_on_the_ladder_and_can_recover(factory_and_app):
    factory, app = factory_and_app
    store_series(factory)
    down = refresh.StepResult("failed", "fred returned 503: unavailable")
    ok = refresh.StepResult("ok", "1 of 1 series loaded")
    executor = Scripted(down, down, ok, refresh.StepResult("ok", "all on schedule"))
    run, waits = _run(factory, app, executor)
    assert run.status == "succeeded"
    assert len(waits) == 2 and 12 <= waits[0] <= 18 and 48 <= waits[1] <= 72
    assert [s.status for s in run.steps] == ["ok", "ok"]


def test_a_feed_that_never_recovers_is_degraded_after_the_last_rung(factory_and_app):
    factory, app = factory_and_app
    store_series(factory)
    down = refresh.StepResult("failed", "fred request failed: ConnectError")
    run, waits = _run(factory, app, Scripted(down))
    assert len(waits) == 5
    assert run.steps[0].status == "degraded" and "still failing" in run.steps[0].detail
    assert run.status == "failed"
    assert run.steps[-1].command == "check-data"  # the release check still ran, last


def test_a_403_is_never_asked_again_and_the_block_outlasts_the_run(factory_and_app):
    factory, app = factory_and_app
    store_series(factory)
    executor = Scripted(refresh.StepResult("failed", "fred returned 403: forbidden"))
    run, waits = _run(factory, app, executor)
    assert waits == [] and executor.calls == 2  # the ingest once, then only the release check
    assert run.steps[0].status == "failed"
    with factory() as session:
        assert set(BlockStore(session).all()) == {"fred"}  # rule 28: until the owner clears it
        later = refresh.plan(session, app.state.settings, TODAY, force=True)
        assert all(
            s.skip_reason and "blocked" in s.skip_reason for s in later if s.source == "fred"
        )
        assert BlockStore(session).clear("fred") and not BlockStore(session).clear("fred")
        again = refresh.plan(session, app.state.settings, TODAY)
        assert any(s.source == "fred" and s.skip_reason is None for s in again)


def test_a_429_is_retried_on_the_ladder_and_blocks_the_supplier_only_if_it_outlasts_it(
    factory_and_app,
):
    factory, app = factory_and_app
    store_series(factory)
    busy = refresh.StepResult("failed", "fred returned 429: too many requests")
    run, waits = _run(factory, app, Scripted(busy))
    assert len(waits) == len(refresh.RETRY_LADDER)  # every rung was tried
    assert run.steps[0].status == "degraded"
    with factory() as session:
        assert set(BlockStore(session).all()) == {"fred"}
        BlockStore(session).clear("fred")
    recovers = Scripted(busy, refresh.StepResult("ok", "1 of 1 series loaded"))
    run, waits = _run(factory, app, recovers)
    assert len(waits) == 1 and run.steps[0].status == "ok"
    with factory() as session:
        assert BlockStore(session).all() == {}


def test_the_ladder_stops_when_the_run_has_no_time_left(factory_and_app):
    factory, app = factory_and_app
    store_series(factory)
    down = refresh.StepResult("failed", "fred returned 502: bad gateway")
    run, waits = _run(factory, app, Scripted(down), budget_seconds=1)
    assert waits == [] and run.steps[0].status == "degraded"


def test_classifying_a_failure():
    result = refresh.StepResult
    assert refresh.transient(result("failed", "timed out after 1800 s"))
    assert refresh.transient(result("failed", "imf returned 504: gateway timeout"))
    assert not refresh.transient(result("failed", "imf returned 403: forbidden"))
    assert refresh.refused(result("failed", "bis returned 403: forbidden"))
    assert not refresh.refused(result("failed", "bis returned 429: too many requests"))
    assert refresh.transient(result("failed", "bis returned 429: too many requests"))
    assert refresh.throttled(result("failed", "bis returned 429: too many requests"))
    assert not refresh.transient(result("failed", "no such series"))
    assert not refresh.transient(result("ok", "returned 503"))


# --- the commands a refresh runs --------------------------------------------------------------


class _Done:
    def __init__(self, code, out):
        self.returncode, self.stdout, self.stderr = code, out, ""


def _run_with(monkeypatch, code, out, step):
    seen = {}

    def fake(cmd, **kwargs):
        seen["cmd"], seen["env"] = cmd, kwargs["env"]
        return _Done(code, out)

    monkeypatch.setattr(refresh.subprocess, "run", fake)
    return refresh.subprocess_executor(step, 5), seen


def test_ingest_steps_defer_the_release_check_and_the_final_step_runs_it(monkeypatch):
    step = refresh.Step("ingest-ecb", "ecb", ("A", "B"))
    result, seen = _run_with(monkeypatch, 0, "A  3 new\nB  1 new\n", step)
    assert seen["cmd"][-3:] == ["ingest-ecb", "A", "B"] and seen["env"][refresh.DEFER_ENV] == "1"
    assert result == refresh.StepResult("ok", "2 of 2 series loaded")
    check = refresh.Step("check-data", "release check", ())
    result, seen = _run_with(monkeypatch, 1, "x\n1000 of 1016 on schedule; NOT USABLE: a", check)
    assert refresh.DEFER_ENV not in seen["env"] or seen["env"].get(refresh.DEFER_ENV) != "1"
    assert result.status == "overdue" and "1000 of 1016" in result.detail


def test_a_step_that_read_the_download_files_says_so(monkeypatch):
    step = refresh.Step("ingest-bis", "bis", ("A",))
    result, _ = _run_with(monkeypatch, 0, "A  3 new\nNOTE: the BIS service is down\n", step)
    assert result == refresh.StepResult("ok", "1 of 1 series loaded; the BIS service is down")
    staging = refresh.Step("ingest-staged", "staging", ("A",))
    out = "NOTE: the BIS service is down\nstaged: 1 of 1 candidates loaded\n"
    result, _ = _run_with(monkeypatch, 0, out, staging)
    assert result.detail == "staged: 1 of 1 candidates loaded; the BIS service is down"


def test_an_ingest_that_cannot_load_a_series_is_a_failed_step(monkeypatch):
    step = refresh.Step("ingest-ecb", "ecb", ("A", "B"))
    result, _ = _run_with(monkeypatch, 1, "A  3 new\nB  FAILED: the ECB returned 500\n", step)
    assert result.status == "failed" and result.detail.startswith("1 of 2 series loaded")
    assert "the ECB returned 500" in result.detail


def test_a_slow_step_is_stopped_and_reported(monkeypatch):
    def slow(cmd, **kwargs):
        raise refresh.subprocess.TimeoutExpired(cmd, kwargs["timeout"])

    monkeypatch.setattr(refresh.subprocess, "run", slow)
    result = refresh.subprocess_executor(refresh.Step("ingest-ons", "ons", ("X",)), 7)
    assert result == refresh.StepResult("failed", "timed out after 7 s")


def test_the_cli_skips_its_own_release_check_only_when_the_refresh_defers_it(monkeypatch, capsys):
    from app import cli

    monkeypatch.delenv(cli.DEFER_CHECKS_ENV, raising=False)
    assert not cli._deferred()
    monkeypatch.setenv(cli.DEFER_CHECKS_ENV, "1")
    assert cli._deferred() and cli._release_check(None) == []
    cli._finish_report([])  # prints nothing and does not run the doctor
    assert capsys.readouterr().out == ""
