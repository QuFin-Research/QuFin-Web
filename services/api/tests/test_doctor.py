"""QuFin Doctor (Rule 36): each check finds its fault, and --fix repairs only what is safe."""

# Fixtures imported from test_macro_api are used by name, which ruff reads as redefinition.
# ruff: noqa: F811

from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import text

from app.data.indicator_concepts import SERIES_CONCEPTS
from app.data.taxonomy import COUNTRIES
from app.jobs import doctor
from app.stores.macro import MacroStore, SeriesMeta, Vintage
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

TODAY = date(2026, 11, 13)
OPEN = date(9999, 12, 31)


def put(session, series_id, country="US", adjustment="Seasonally Adjusted", frequency="Monthly"):
    MacroStore(session).replace_series(
        SeriesMeta(
            id=series_id,
            source="fred",
            title=f"{series_id} (test)",
            units="Percent",
            frequency=frequency,
            seasonal_adjustment=adjustment,
            country=country,
            dimension="labour",
            last_updated=None,
            cycle="lagging",
        ),
        [
            Vintage(date(2026, m, 1), date(2026, m, 1) + timedelta(days=20), OPEN, 4.0 + m / 10)
            for m in range(1, 10)
        ],
    )
    session.commit()


def found(report, check):
    return [f for f in report.findings if f.check == check]


def test_a_clean_series_raises_none_of_the_per_series_checks(db_session):
    put(db_session, "UNRATE")
    report = doctor.run(db_session, TODAY)
    for check in ("orphaned vintages", "non-finite values", "vintage dates", "SA/NSA tag"):
        assert found(report, check) == [], check


def test_orphaned_vintages_are_found_and_deleted_only_with_fix(db_session):
    put(db_session, "UNRATE")
    db_session.execute(
        text(
            "INSERT INTO macro_observations VALUES ('GONE', '2026-01-01', '2026-02-01', "
            "'9999-12-31', 1.0)"
        )
    )
    db_session.commit()
    assert found(doctor.run(db_session, TODAY), "orphaned vintages")[0].detail == "1 rows"
    repaired = doctor.run(db_session, TODAY, fix=True)
    assert found(repaired, "orphaned vintages")[0].fixed
    assert found(doctor.run(db_session, TODAY), "orphaned vintages") == []
    remaining = db_session.execute(
        text("SELECT COUNT(*) FROM macro_observations WHERE series_id = 'UNRATE'")
    ).scalar()
    assert remaining == 9  # the healthy series was not touched


def test_values_that_are_not_finite_are_found_and_removed_with_fix(db_session):
    put(db_session, "UNRATE")
    db_session.execute(
        text(
            "UPDATE macro_observations SET value = 1e309 WHERE series_id = 'UNRATE' "
            "AND period = '2026-03-01'"
        )
    )
    db_session.commit()
    assert found(doctor.run(db_session, TODAY), "non-finite values")
    assert found(doctor.run(db_session, TODAY, fix=True), "non-finite values")[0].fixed
    assert found(doctor.run(db_session, TODAY), "non-finite values") == []


def test_reversed_vintages_are_deleted_and_overlapping_ones_only_flagged(db_session):
    put(db_session, "UNRATE")
    db_session.execute(
        text(
            "UPDATE macro_observations SET realtime_start = '2026-12-01', realtime_end = "
            "'2026-11-01' WHERE series_id = 'UNRATE' AND period = '2026-01-01'"
        )
    )
    db_session.execute(
        text(
            "INSERT INTO macro_observations VALUES ('UNRATE', '2026-02-01', '2026-02-10', "
            "'9999-12-31', 9.9)"
        )
    )
    db_session.commit()
    report = doctor.run(db_session, TODAY, fix=True)
    messages = " ".join(f.detail for f in found(report, "vintage dates"))
    assert "start after they end" in messages and "overlap" in messages
    fixed = {f.detail.split()[1]: f.fixed for f in found(report, "vintage dates")}
    assert fixed["rows"] is True  # the reversed row is deleted, so the next ingest refetches it
    assert not any("overlap" in f.detail and f.fixed for f in found(report, "vintage dates"))
    remaining = doctor.run(db_session, TODAY)
    details = " ".join(f.detail for f in found(remaining, "vintage dates"))
    assert "start after they end" not in details and "overlap" in details
    quick = doctor.run(db_session, TODAY, quick=True)  # the overlap scan is the slow one
    assert "overlap" not in " ".join(f.detail for f in found(quick, "vintage dates"))


def test_two_series_for_one_country_and_indicator_are_a_duplicate(db_session, monkeypatch):
    put(db_session, "UNRATE")
    put(db_session, "ICSA")
    monkeypatch.setitem(SERIES_CONCEPTS, ("US", "ICSA"), SERIES_CONCEPTS[("US", "UNRATE")])
    dup = found(doctor.run(db_session, TODAY), "duplicate indicator")
    assert len(dup) == 1 and "UNRATE (fred)" in dup[0].detail and "ICSA (fred)" in dup[0].detail
    assert not dup[0].fixed  # which one to keep is a person's decision (rule 16)


def test_a_series_without_an_adjustment_tag_is_an_error(db_session):
    put(db_session, "UNRATE", adjustment=" ")
    assert found(doctor.run(db_session, TODAY), "SA/NSA tag")[0].subject == "UNRATE"


def test_a_stale_canonical_code_is_rederived_with_fix(db_session):
    put(db_session, "UNRATE")
    db_session.execute(
        text("UPDATE macro_series SET canonical_code = 'USA.LABOR.UNEMPLOYMENT_RATE.M.NSA'")
    )
    db_session.commit()
    assert found(doctor.run(db_session, TODAY), "canonical code")
    assert found(doctor.run(db_session, TODAY, fix=True), "canonical code")[0].fixed
    assert found(doctor.run(db_session, TODAY), "canonical code") == []


def test_series_outside_the_catalog_are_reported_never_removed_by_the_doctor(db_session):
    put(db_session, "NOT_IN_CATALOG")
    report = doctor.run(db_session, TODAY)
    assert found(report, "stale series")[0].subject == "NOT_IN_CATALOG"
    assert "prune-stale" in found(report, "stale series")[0].detail
    assert not found(doctor.run(db_session, TODAY, fix=True), "stale series")[0].fixed
    assert MacroStore(db_session).get_series("NOT_IN_CATALOG") is not None  # rule 36


def _prune_command(db_session, monkeypatch, *argv):
    from contextlib import contextmanager

    from app import cli

    monkeypatch.setattr(cli, "upgrade_to_head", lambda _engine: None)
    monkeypatch.setattr(cli, "get_engine", lambda: None)
    monkeypatch.setattr(doctor, "backup_database", lambda _session: "backup.db")

    @contextmanager
    def scope():
        yield db_session

    monkeypatch.setattr(cli, "session_scope", scope)
    return cli.main(["prune-stale", *argv])


def test_prune_stale_removes_series_only_when_told_to(db_session, monkeypatch, capsys):
    put(db_session, "NOT_IN_CATALOG")
    assert _prune_command(db_session, monkeypatch) == 1  # lists, removes nothing
    assert MacroStore(db_session).get_series("NOT_IN_CATALOG") is not None
    assert _prune_command(db_session, monkeypatch, "--yes") == 0
    assert MacroStore(db_session).get_series("NOT_IN_CATALOG") is None
    assert "backup" in capsys.readouterr().out


def test_every_catalog_series_missing_from_the_database_is_an_error(db_session):
    report = doctor.run(db_session, TODAY)
    assert "never been ingested" in found(report, "missing series")[0].detail


def test_a_series_past_its_release_window_is_reported_as_frozen_with_the_way_out(db_session):
    put(db_session, "UNRATE")
    report = doctor.run(db_session, TODAY + timedelta(days=400))
    frozen = found(report, "frozen or overdue")
    assert frozen[0].subject == "UNRATE" and "quarantine" in frozen[0].detail


def test_the_taxonomy_must_hold_all_87_countries_and_countries_without_data_are_listed(
    db_session,
):
    assert len(COUNTRIES) == doctor.EXPECTED_COUNTRIES == 87
    put(db_session, "UNRATE")
    report = doctor.run(db_session, TODAY)
    assert found(report, "country taxonomy") == []
    warning = found(report, "country data")[0]
    assert (
        warning.level == "warning"
        and "Germany" in warning.detail
        and "United States" not in (warning.detail)
    )


def test_a_file_database_is_backed_up_before_a_destructive_fix(tmp_path, monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.stores.db import Base

    path = tmp_path / "test.db"
    engine = create_engine(f"sqlite:///{path}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        put(session, "UNRATE")
        session.execute(
            text(
                "INSERT INTO macro_observations VALUES ('GONE', '2026-01-01', '2026-02-01', "
                "'9999-12-31', 1.0)"
            )
        )
        session.commit()
        report = doctor.run(session, TODAY, fix=True)
    assert report.backup is not None and report.backup.exists()
    assert report.backup.name.startswith("test.doctor-") and report.backup.suffix == ".db"
    assert "backup" in doctor.format_report(report)


def test_the_report_says_when_the_database_is_healthy_and_how_many_problems_otherwise():
    assert doctor.format_report(doctor.DoctorReport([], None)).endswith("healthy")
    report = doctor.DoctorReport(
        [
            doctor.Finding("orphaned vintages", "error", "t", "1 rows"),
            doctor.Finding("country data", "warning", "50 countries", "none"),
            doctor.Finding("stale series", "warning", "X", "stored", True),
        ],
        None,
    )
    assert "1 errors, 1 warnings" in doctor.format_report(report)
    assert "FIXED" in doctor.format_report(report)


@pytest.mark.parametrize("command", ["doctor", "ingest-eurostat", "ingest-ons"])
def test_the_commands_are_registered(command):
    from app.cli import main

    with pytest.raises(SystemExit) as stop:
        main([command, "--help"])
    assert stop.value.code == 0


def test_unpopulated_pairs_list_the_tier_3_portal_and_the_check_date(db_session, monkeypatch):
    # Eight countries hold unemployment, so it counts as a widely held indicator.
    for n, country in enumerate(["US", "GB", "FR", "IT", "JP", "CA", "AU", "KR"]):
        series_id = f"T{n}"
        put(db_session, series_id, country=country)
        monkeypatch.setitem(SERIES_CONCEPTS, (country, series_id), "unemployment_rate")
    gaps = doctor.unpopulated_pairs(db_session)
    germany = next(g for g in gaps if g.iso3 == "DEU")
    assert germany.indicator == "Unemployment Rate" and germany.registered == date(2026, 11, 13)
    assert "Destatis GENESIS" in germany.portal and "terms not yet read" in germany.portal
    assert not any(g.iso3 == "USA" for g in gaps)  # the US holds it
    iceland = next(g for g in gaps if g.iso3 == "ISL")
    assert iceland.registered is None and "UNECE" in iceland.portal  # no national portal registered
    report = doctor.run(db_session, TODAY)
    summary = found(report, "unpopulated pairs")[0]
    assert summary.level == "warning" and "doctor --gaps" in summary.detail
    text = doctor.format_gaps(gaps)
    assert "Germany" in text and "unpopulated pairs" in text.splitlines()[-1]


def test_no_gap_is_reported_when_nothing_is_widely_held(db_session):
    put(db_session, "UNRATE")  # one country is not a widely held indicator
    assert doctor.unpopulated_pairs(db_session) == []
    assert "no unpopulated" in doctor.format_gaps([])
    assert found(doctor.run(db_session, TODAY), "unpopulated pairs") == []


def test_the_refresh_command_runs_the_plan_outside_the_server_and_one_at_a_time(
    db_session, monkeypatch, capsys
):
    """A scheduler starts `refresh`; it records the run like the panel's button and does not start
    a second one while one is running."""
    from contextlib import contextmanager

    from app import cli
    from app.jobs import refresh
    from app.stores.jobs import JobStore

    monkeypatch.setattr(cli, "upgrade_to_head", lambda _engine: None)
    monkeypatch.setattr(cli, "get_engine", lambda: None)

    @contextmanager
    def scope():
        yield db_session

    monkeypatch.setattr(cli, "session_scope", scope)
    monkeypatch.setattr(
        refresh,
        "plan",
        lambda *_args, **_kwargs: [refresh.Step("ingest-fred", "fred", ("UNRATE",))],
    )
    monkeypatch.setattr(refresh, "record_attempts", lambda *_args: None)
    ran = []

    def execute(run_id, factory, steps, **_kwargs):
        ran.append(run_id)
        with factory() as session:
            JobStore(session).finish(run_id, "succeeded")

    monkeypatch.setattr(refresh, "execute", execute)
    assert cli.main(["refresh"]) == 0 and len(ran) == 1
    run = JobStore(db_session).get(ran[0])
    assert run.status == "succeeded" and run.requested_by == "scheduler"
    # while a run is in progress a second command starts nothing
    JobStore(db_session).start(refresh.JOB, "admin@example.com")
    assert cli.main(["refresh"]) == 0 and len(ran) == 1
    assert "another refresh is running" in capsys.readouterr().out


def test_a_new_hole_is_flagged_even_in_a_series_that_already_has_a_recorded_one(
    db_session, monkeypatch
):
    """A series with a recorded hole used to be left out of the check altogether."""
    put(db_session, "UNRATE")

    def cut(month):
        db_session.execute(
            text("DELETE FROM macro_observations WHERE series_id = 'UNRATE' AND period = :p"),
            {"p": month},
        )
        db_session.commit()
        return found(doctor.run(db_session, TODAY), "unexplained hole")

    months = [
        str(p)[:10]
        for (p,) in db_session.execute(
            text("SELECT period FROM macro_observations WHERE series_id = 'UNRATE' ORDER BY 1")
        )
    ]
    first, second = months[1], months[-2]
    listed = {"UNRATE": {date.fromisoformat(first)}}
    monkeypatch.setattr(doctor, "load_known_holes", lambda _today, *jump_list: listed)
    assert cut(first) == []  # listed: already known
    (finding,) = cut(second)
    assert finding.subject == "UNRATE" and second in finding.detail


def test_a_jump_is_a_warning_until_it_is_listed(db_session, monkeypatch):
    put(db_session, "UNRATE")
    last = db_session.execute(
        text("SELECT max(period) FROM macro_observations WHERE series_id = 'UNRATE'")
    ).scalar_one()
    period = date.fromisoformat(str(last)[:10])
    monkeypatch.setattr(doctor, "jumps", lambda points: [period])
    (finding,) = found(doctor.run(db_session, TODAY), "jump")
    assert finding.subject == "UNRATE" and finding.level == "warning"
    listed = {"UNRATE": {period}}
    monkeypatch.setattr(doctor, "load_known_holes", lambda _today, *path: listed if path else {})
    assert found(doctor.run(db_session, TODAY), "jump") == []


def test_a_hole_past_its_review_date_is_not_excused_by_the_intake_record(db_session, monkeypatch):
    put(db_session, "UNRATE")
    rows = db_session.execute(
        text("SELECT period FROM macro_observations WHERE series_id = 'UNRATE' ORDER BY period")
    )
    gone = str([p for (p,) in rows][1])[:10]
    db_session.execute(
        text("DELETE FROM macro_observations WHERE series_id = 'UNRATE' AND period = :p"),
        {"p": gone},
    )
    db_session.commit()
    record = SimpleNamespace(missing_periods="1")
    monkeypatch.setattr(doctor, "load_records", lambda: {"UNRATE": record})
    monkeypatch.setattr(doctor, "DEFAULT_START", date.min)
    listed = {"UNRATE": {date.fromisoformat(gone)}}  # listed, and its review date has passed
    monkeypatch.setattr(
        doctor, "load_known_holes", lambda today, *p: listed if today == date.min else {}
    )
    (finding,) = found(doctor.run(db_session, TODAY), "unexplained hole")
    assert finding.subject == "UNRATE"
