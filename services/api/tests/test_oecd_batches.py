"""The OECD ingest stops cleanly when the hourly budget is spent, and the rest waits."""

from datetime import date

import httpx

from app.connectors.ledger import RequestLedger
from app.connectors.oecd import OecdClient
from app.jobs import ingest_oecd
from tests.test_macro_api import db_session  # noqa: F401  (fixture)


def test_a_spent_budget_defers_the_remaining_series_without_failing_them(tmp_path, db_session):  # noqa: F811
    ledger = RequestLedger(tmp_path / "l.json")
    for _ in range(40):
        ledger.record("oecd", 3600.0)  # the hour's budget is already used
    client = OecdClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(500)),
        ledger=ledger,
        sleep=lambda _s: None,
    )
    ids = ["OECD_BOP_SBAL_CAN", "OECD_BOP_SBAL_JPN"]
    results = ingest_oecd.ingest(client, db_session, ids, date(2020, 1, 1), sleep=lambda _s: None)
    assert [r.series_id for r in results] == ids
    assert all(r.error and r.error.startswith("deferred:") for r in results)
