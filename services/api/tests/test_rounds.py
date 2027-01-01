"""The scheduler asks each supplier as its own run. The last run shown is the whole round, and a
run says how many new or revised figures it brought."""

# Fixtures and helpers imported from the other test modules are used by name.
# ruff: noqa: F811

from datetime import UTC, date, datetime, timedelta

from app.jobs import refresh
from app.stores.jobs import FAILED, SUCCEEDED, JobStore
from app.stores.macro import MacroStore, SeriesMeta
from tests.test_admin_api import ADMIN, TODAY, app, factory_and_app, signed_in  # noqa: F401

NOW = datetime(2026, 10, 25, 9, 0, tzinfo=UTC)


def lane(factory, started, source, status=SUCCEEDED, by="scheduler", series=("A",)):
    with factory() as session:
        jobs = JobStore(session)
        run = jobs.start(refresh.JOB, by, started)
        step = refresh.Step(f"ingest-{source}", source, series)
        jobs.set_steps(run.id, refresh.summarize_steps([step]))
        jobs.finish(run.id, status, None, started + timedelta(minutes=1))
    return run.id


def test_the_suppliers_asked_together_are_one_round(factory_and_app):
    factory, app = factory_and_app
    lane(factory, NOW - timedelta(hours=1), "eia")
    lane(factory, NOW, "fred", series=("A", "B"))
    lane(factory, NOW, "fred", series=("C",))  # the release lane of the same supplier
    lane(factory, NOW, "imf", FAILED)
    runs = signed_in(app, ADMIN).get("/v1/admin/timetable").json()["runs"]
    assert len(runs) == 2
    last = runs[0]
    assert last["status"] == "failed"
    assert {s["source"]: s["series"] for s in last["sources"]} == {"fred": 3, "imf": 1}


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
    )


def test_a_run_counts_the_new_and_revised_figures_it_brought(
    factory_and_app, monkeypatch, tmp_path
):
    factory, app = factory_and_app
    monkeypatch.setenv("QUFIN_THROTTLE_FILE", str(tmp_path / "requests.db"))

    def due(period):
        return period + timedelta(days=35)

    figures = [(date(2026, 8, 1), 4.0), (date(2026, 9, 1), 4.1)]
    with factory() as session:
        MacroStore(session).record_latest(meta(), figures, due, TODAY)

    def executor(step, _timeout):
        monkeypatch.setenv("QUFIN_RUN_ID", step.run_id)
        later = [figures[0], (date(2026, 9, 1), 4.3), (date(2026, 10, 1), 4.2)]
        with factory() as session:
            MacroStore(session).record_latest(meta(), later, due, TODAY)
        return refresh.StepResult("ok", "1 of 1 series loaded")

    with factory() as session:
        run = JobStore(session).start(refresh.JOB, "scheduler", NOW)
    # two steps of one supplier: the figures are counted once
    steps = [refresh.Step("ingest-fred", "fred", ("UNRATE",))] * 2
    refresh.execute(run.id, factory, steps, executor, sleep=lambda _: None)
    before = lane(factory, NOW - timedelta(hours=1), "eia")

    rows = signed_in(app, ADMIN).get("/v1/admin/runs").json()
    assert {r["id"]: r["figures"] for r in rows} == {run.id: 2, before: None}


def test_a_run_lists_what_it_asked_and_what_changed(factory_and_app, monkeypatch, tmp_path):
    factory, app = factory_and_app
    monkeypatch.setenv("QUFIN_THROTTLE_FILE", str(tmp_path / "requests.db"))

    def due(period):
        return period + timedelta(days=35)

    with factory() as session:
        MacroStore(session).record_latest(meta(), [(date(2026, 9, 1), 4.1)], due, TODAY)

    def executor(step, _timeout):
        monkeypatch.setenv("QUFIN_RUN_ID", step.run_id)
        later = [(date(2026, 9, 1), 4.3), (date(2026, 10, 1), 4.2)]
        with factory() as session:
            MacroStore(session).record_latest(meta(), later, due, TODAY)
        return refresh.StepResult("ok", "1 of 1 series loaded")

    with factory() as session:
        run = JobStore(session).start(refresh.JOB, "scheduler", NOW)
    refresh.execute(run.id, factory, [refresh.Step("ingest-fred", "fred", ("UNRATE",))], executor)

    found = signed_in(app, ADMIN).get(f"/v1/admin/runs/{run.id}").json()
    [asked] = found["series"]
    assert (asked["source"], asked["seriesId"], asked["title"]) == (
        "fred",
        "UNRATE",
        "Unemployment",
    )
    assert (asked["latestPeriod"], asked["latestValue"], asked["figures"]) == ("2026-10-01", 4.2, 2)
    assert [(f["period"], f["before"], f["value"]) for f in found["figures"]] == [
        ("2026-09-01", 4.1, 4.3),
        ("2026-10-01", None, 4.2),
    ]
