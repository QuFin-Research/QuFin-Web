"""A run shows what it asked, and a failed, slow or retrying run raises an alarm (rule 36)."""

from datetime import UTC, datetime, timedelta

import pytest

from app.connectors.throttle import Throttle
from app.jobs import refresh, run_log
from app.stores.jobs import FAILED, SUCCEEDED, JobStore
from tests.test_admin_api import ADMIN, factory_and_app, signed_in  # noqa: F401

# ruff: noqa: F811


@pytest.fixture
def gate(monkeypatch, tmp_path):
    monkeypatch.setenv("QUFIN_THROTTLE_FILE", str(tmp_path / "requests.db"))
    return Throttle()


def run_of(factory, status=SUCCEEDED, minutes=1, source="fred", ago=timedelta(hours=1)):
    started = datetime.now(UTC) - ago
    with factory() as session:
        jobs = JobStore(session)
        run = jobs.start(refresh.JOB, "scheduler", started)
        step = refresh.Step(f"ingest-{source}", source, ("A", "B"))
        jobs.set_steps(run.id, refresh.summarize_steps([step]))
        jobs.finish(run.id, status, None, started + timedelta(minutes=minutes))
    return run.id


def ask(gate, run, what, status, source="fred"):
    gate.answered(gate.sent(source, what, run), status)


def titles(factory):
    with factory() as session:
        return [a.title for a in run_log.alerts(session, datetime.now(UTC))]


def test_a_run_says_what_it_asked_again(factory_and_app, gate):
    factory, app = factory_and_app
    run = run_of(factory)
    for what, status in (("a", 500), ("a", 500), ("a", 200), ("b", 200), ("b", 200)):
        ask(gate, run, what, status)
    ask(gate, "another-run", "c", 200)
    client = signed_in(app, ADMIN)
    [row] = client.get("/v1/admin/runs").json()
    assert (row["requests"], row["different"], row["failedRequests"], row["retries"]) == (
        5,
        2,
        2,
        2,
    )
    assert (row["trigger"], row["series"], row["seconds"]) == ("scheduler", 2, 60)
    found = client.get(f"/v1/admin/runs/{run}").json()
    [fred] = found["suppliers"]
    assert (fred["source"], fred["requests"], fred["retries"]) == ("fred", 5, 2)
    assert [(a["what"], a["attempt"]) for a in found["asks"]] == [
        ("a", 1),
        ("a", 2),
        ("a", 3),
        ("b", 1),
        ("b", 2),
    ]


def test_the_list_is_filtered(factory_and_app, gate):
    factory, app = factory_and_app
    run_of(factory, source="fred")
    failed = run_of(factory, FAILED, source="imf")
    client = signed_in(app, ADMIN)
    for query in ("status=failed", "supplier=imf"):
        assert [r["id"] for r in client.get(f"/v1/admin/runs?{query}").json()] == [failed]
    assert client.get("/v1/admin/runs?trigger=button").json() == []


def test_a_run_from_before_the_record_shows_only_what_it_counted(factory_and_app, gate):
    factory, app = factory_and_app
    run_of(factory)
    [row] = signed_in(app, ADMIN).get("/v1/admin/runs").json()
    assert (row["requests"], row["different"], row["retries"]) == (None, None, None)


def test_a_healthy_run_raises_nothing(factory_and_app, gate):
    factory, _app = factory_and_app
    run = run_of(factory, minutes=14)
    for i in range(20):
        ask(gate, run, str(i), 200)
    assert titles(factory) == []


def test_a_slow_a_failed_and_a_retrying_run_each_raise_one_alarm(factory_and_app, gate):
    factory, _app = factory_and_app
    run_of(factory, minutes=16)
    run_of(factory, FAILED)
    run_of(factory, FAILED)
    run = run_of(factory)
    for i in range(8):
        ask(gate, run, str(i), 200)
    for status in (500, 200, 500, 200):
        ask(gate, run, "x", status)
    assert sorted(titles(factory)) == [
        "2 refresh runs failed",
        "A refresh run took over 15 minutes",
        "A refresh run tried again more than 10% of requests",
    ]


def test_yesterdays_trouble_is_over(factory_and_app, gate):
    factory, _app = factory_and_app
    run_of(factory, FAILED, ago=timedelta(hours=25))
    assert titles(factory) == []


def test_each_trouble_is_notified_once_and_old_ones_not_at_all(factory_and_app, gate):
    factory, _app = factory_and_app
    run_of(factory, FAILED)
    with factory() as session:
        assert run_log.newly(session, datetime.now(UTC)) == []
    run_of(factory, FAILED)
    with factory() as session:
        assert run_log.newly(session, datetime.now(UTC)) == ["A refresh run failed"]
        assert run_log.newly(session, datetime.now(UTC)) == []
