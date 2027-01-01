"""The daily read of every recorded series at its source: what it says when a supplier stops
answering, when its own time is up, and when another job holds the database."""

import json
from datetime import date, timedelta

import pytest
from sqlalchemy.exc import OperationalError

from app.connectors.base import SourceError
from app.jobs import daily_check, source_check
from app.jobs.probe import summarise
from app.stores.db import patiently
from app.stores.held_loads import HeartbeatRow
from app.stores.jobs import BlockStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

TODAY = date(2026, 12, 31)
MONTHS = [(date(2026, m, 1), float(m)) for m in range(1, 13)]


class Client:
    refused = False

    def close(self) -> None:
        pass


class Record:
    offered_first = offered_first_in_scope = "2026-01-01"
    offered_last = "2026-12-01"
    frequency = "Monthly"
    missing_periods = "0"


@pytest.fixture
def world(monkeypatch):
    """Four OECD series and one of the ECB; `answers` decides what each read does."""
    ids = ["OECD_A", "OECD_B", "OECD_C", "OECD_D", "ECB_A"]
    answers: dict = {}
    asked: list[str] = []

    def probe(series_id, client):
        asked.append(series_id)
        result = answers.get(series_id)
        if callable(result):
            return result(client)
        return summarise(MONTHS, "Monthly")

    monkeypatch.setattr(source_check, "load_records", lambda: {i: Record() for i in ids})
    monkeypatch.setattr(source_check.probe, "source_of", lambda i: i.split("_")[0].lower())
    monkeypatch.setattr(source_check.probe, "probe", probe)
    monkeypatch.setattr(source_check, "READ_EVERY", 1)  # the whole list in one run
    return answers, asked


def refuse(client):
    client.refused = True
    raise SourceError("oecd returned 429: Too Many Requests")


def defer(_client):
    exc = SourceError("oecd request budget (25 per 60 minutes) is spent")
    exc.deferred = True
    raise exc


def test_a_supplier_that_refuses_is_reported_once_and_never_as_a_difference(db_session, world):  # noqa: F811
    answers, asked = world
    answers["OECD_B"] = refuse
    found = source_check.run(db_session, TODAY, lambda _s: Client())
    assert found.errors == ["source refused: oecd"]
    assert "OECD_C" not in asked and "ECB_A" in asked


def test_a_spent_request_budget_is_no_error_and_the_rest_go_first_next_time(db_session, world):  # noqa: F811
    answers, asked = world
    answers["OECD_C"] = defer
    found = source_check.run(db_session, TODAY, lambda _s: Client())
    assert found.errors == [] and found.waiting == 2
    answers.clear()
    asked.clear()
    again = source_check.run(db_session, TODAY + timedelta(days=1), lambda _s: Client())
    assert asked[:2] == ["OECD_C", "OECD_D"] and again.waiting == 0


def test_series_left_unread_for_too_long_are_errors(db_session, world):  # noqa: F811
    answers, _ = world
    answers["OECD_A"] = defer  # the budget is the supplier's: all four wait
    source_check.run(db_session, TODAY, lambda _s: Client())
    late = source_check.run(db_session, TODAY + timedelta(days=46), lambda _s: Client())
    assert late.errors == [f"source not read for 45 days: OECD_{x}" for x in "ABCD"]


def test_a_difference_is_kept_until_the_series_is_read_again(db_session, world):  # noqa: F811
    answers, _ = world
    answers["OECD_A"] = lambda _c: summarise(MONTHS[3:], "Monthly")
    first = source_check.run(db_session, TODAY, lambda _s: Client())
    assert first.errors == ["source differs: OECD_A"]
    answers["OECD_A"] = defer
    assert source_check.run(db_session, TODAY, lambda _s: Client()).errors == first.errors
    answers.clear()
    assert source_check.run(db_session, TODAY + timedelta(days=1), lambda _s: Client()).errors == []


def test_a_run_reads_one_share_and_the_next_run_the_following_one(db_session, world, monkeypatch):  # noqa: F811
    asked = world[1]
    monkeypatch.setattr(source_check, "READ_EVERY", 3)  # five series: two a day
    first = source_check.run(db_session, TODAY, lambda _s: Client())
    assert first.read == 2 and len(asked) == 2
    source_check.run(db_session, TODAY, lambda _s: Client())
    assert len(asked) == 2  # the day's share is spent
    source_check.run(db_session, TODAY + timedelta(days=1), lambda _s: Client())
    assert len(set(asked)) == 4


def test_a_series_that_differs_is_read_again_on_top_of_the_share(db_session, world, monkeypatch):  # noqa: F811
    answers, asked = world
    monkeypatch.setattr(source_check, "READ_EVERY", 5)  # one a day
    answers["ECB_A"] = lambda _c: summarise(MONTHS[3:], "Monthly")
    source_check.run(db_session, TODAY, lambda _s: Client())
    assert asked == ["ECB_A"]
    asked.clear()
    source_check.run(db_session, TODAY + timedelta(days=1), lambda _s: Client())
    assert "ECB_A" in asked and len(asked) == 2


def test_re_reads_of_differing_series_are_capped_at_one_more_share(db_session, world, monkeypatch):  # noqa: F811
    answers, asked = world
    for series_id in ("OECD_A", "OECD_B", "OECD_C", "OECD_D", "ECB_A"):
        answers[series_id] = lambda _c: summarise(MONTHS[3:], "Monthly")
    source_check.run(db_session, TODAY, lambda _s: Client())  # all five differ
    monkeypatch.setattr(source_check, "READ_EVERY", 3)  # two a day, and two re-reads
    asked.clear()
    source_check.run(db_session, TODAY + timedelta(days=1), lambda _s: Client())
    source_check.run(db_session, TODAY + timedelta(days=1), lambda _s: Client())
    assert len(asked) == 2


def test_no_answer_is_not_called_a_difference(db_session, world):  # noqa: F811
    def down(_client):
        raise SourceError("ecb returned 503")

    world[0]["ECB_A"] = down
    found = source_check.run(db_session, TODAY, lambda _s: Client())
    assert found.errors == ["source did not answer: ECB_A"]


def test_it_stops_inside_its_own_time_and_keeps_what_it_read(db_session, world):  # noqa: F811
    ticks = iter(range(0, 1000, 10))
    found = source_check.run(
        db_session, TODAY, lambda _s: Client(), budget=25, clock=lambda: next(ticks)
    )
    assert found.read == 2 and found.waiting == 3 and found.errors == []
    kept = json.loads(db_session.get(HeartbeatRow, source_check.JOB).detail)
    assert sum(bool(e["read"]) for e in kept.values()) == 2


def test_a_supplier_the_owner_must_clear_is_not_asked(db_session, world):  # noqa: F811
    BlockStore(db_session).block("oecd", "403")
    found = source_check.run(db_session, TODAY, lambda _s: Client())
    assert world[1] == ["ECB_A"] and found.errors == ["source refused: oecd"]


def test_a_locked_database_is_waited_for(db_session):  # noqa: F811
    calls = []

    def work():
        calls.append(1)
        if len(calls) < 3:
            raise OperationalError("select", {}, Exception("database is locked"))
        return "read"

    assert patiently(db_session, work) == "read"

    def broken():
        raise OperationalError("select", {}, Exception("no such table"))

    with pytest.raises(OperationalError):
        patiently(db_session, broken)


def test_the_doctors_findings_survive_a_check_that_is_stopped(db_session, world):  # noqa: F811
    def killed(_client):
        raise KeyboardInterrupt

    said: list[str] = []
    world[0]["OECD_A"] = killed
    with pytest.raises(KeyboardInterrupt):
        daily_check.run(db_session, TODAY, lambda _s: Client(), said.append)
    assert "doctor" in "\n".join(said)
    assert db_session.get(HeartbeatRow, daily_check.JOB) is not None


def test_every_supplier_with_a_request_budget_is_asked_through_the_ledger():
    """The check once asked the OECD for 80 series in a row, was refused after 60 and called the
    other 20 different."""
    from app import cli
    from app.connectors.oecd import OecdClient

    with cli._probe_client("oecd") as client:
        assert isinstance(client, OecdClient) and client.has_ledger
