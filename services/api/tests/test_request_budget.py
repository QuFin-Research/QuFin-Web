"""Suppliers sensitive to "Too Many Requests" are asked in batches, across runs (rule 28)."""

import httpx
import pytest

from app.connectors.base import HttpSource, SourceError
from app.connectors.ledger import RequestLedger
from app.connectors.oecd import OecdClient


class Capped(HttpSource):
    source = "capped"
    batch = (3, 3600.0)


class Clock:
    def __init__(self) -> None:
        self.now = 1_000_000.0

    def __call__(self) -> float:
        return self.now


def _client(ledger, calls):
    def handler(request):
        calls.append(1)
        return httpx.Response(200, json={})

    return Capped("https://x.test", transport=httpx.MockTransport(handler), ledger=ledger)


def test_the_budget_stops_the_connector_before_the_supplier_does(tmp_path):
    clock, calls = Clock(), []
    client = _client(RequestLedger(tmp_path / "l.json", clock), calls)
    for _ in range(3):
        client.get("/a", {})
    with pytest.raises(SourceError) as stopped:
        client.get("/a", {})
    assert stopped.value.deferred and "spent" in str(stopped.value)
    assert len(calls) == 3  # the fourth request was never sent


def test_the_count_survives_a_new_run_and_the_window_slides(tmp_path):
    clock, calls = Clock(), []
    _client(RequestLedger(tmp_path / "l.json", clock), calls).get("/a", {})
    second = _client(RequestLedger(tmp_path / "l.json", clock), calls)  # a new process
    second.get("/a", {})
    second.get("/a", {})
    with pytest.raises(SourceError):
        second.get("/a", {})
    clock.now += 3601  # an hour later the budget is whole again
    third = _client(RequestLedger(tmp_path / "l.json", clock), calls)
    third.get("/a", {})
    assert len(calls) == 4


def test_a_source_without_a_ledger_or_a_budget_is_unlimited():
    calls = []
    client = _client(None, calls)
    for _ in range(10):
        client.get("/a", {})
    assert len(calls) == 10
    assert HttpSource.batch is None


def test_the_ledger_reports_when_a_request_is_allowed_again(tmp_path):
    clock = Clock()
    ledger = RequestLedger(tmp_path / "l.json", clock)
    for _ in range(3):
        ledger.record("capped", 3600.0)
        clock.now += 60
    assert ledger.resume_at("capped", 3, 3600.0) == 1_000_000.0 + 3600.0
    assert RequestLedger(tmp_path / "bad.json").used("capped", 3600.0) == 0
    (tmp_path / "bad.json").write_text("not json")
    assert RequestLedger(tmp_path / "bad.json").used("capped", 3600.0) == 0


def test_the_oecd_takes_its_data_in_batches_of_forty_an_hour():
    assert OecdClient.batch == (40, 3600.0)


def test_a_release_being_polled_may_use_the_requests_kept_in_reserve(tmp_path, monkeypatch):
    class Reserved(Capped):
        batch = (4, 3600.0)
        batch_reserve = 2

    calls = []

    def build(urgent):
        if urgent:
            monkeypatch.setenv("QUFIN_URGENT", "1")
        else:
            monkeypatch.delenv("QUFIN_URGENT", raising=False)

        def handler(request):
            calls.append(urgent)
            return httpx.Response(200, json={})

        return Reserved(
            "https://x.test",
            transport=httpx.MockTransport(handler),
            ledger=RequestLedger(tmp_path / "l.json"),
        )

    bulk = build(False)
    bulk.get("/a", {})
    bulk.get("/a", {})
    with pytest.raises(SourceError):  # a bulk load stops at size - reserve
        bulk.get("/a", {})
    urgent = build(True)  # the scheduled refresh catching a release is not held back
    urgent.get("/a", {})
    urgent.get("/a", {})
    with pytest.raises(SourceError):
        urgent.get("/a", {})
    assert calls == [False, False, True, True]


def test_the_refresh_reports_deferred_series_as_left_for_the_next_run(monkeypatch):
    import subprocess

    from app.jobs import refresh

    out = (
        "OECD_BOP_SBAL_CAN    5 new or revised months\n"
        "OECD_BOP_SBAL_JPN    DEFERRED: oecd request budget (25 per 60 minutes) is spent\n"
        "OECD_BOP_SBAL_KOR    DEFERRED: oecd request budget (25 per 60 minutes) is spent\n"
    )
    monkeypatch.setattr(
        subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, out, "")
    )
    step = refresh.Step(
        "ingest-oecd", "oecd", ("OECD_BOP_SBAL_CAN", "OECD_BOP_SBAL_JPN", "OECD_BOP_SBAL_KOR")
    )
    result = refresh.subprocess_executor(step, 60)
    assert result.status == "ok"  # a deferral is not a failure
    assert "1 of 3 series loaded" in result.detail and "2 left for the next run" in result.detail
