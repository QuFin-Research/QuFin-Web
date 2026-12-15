"""Bank of England Database: CSV parsing, refusal stop, release dates, ingest and catalog."""

# Fixtures imported from test_macro_api are used by name, which ruff reads as redefinition.
# ruff: noqa: F811

from datetime import date

import httpx
import pytest

from app.connectors.boe import BoeClient, BoeError
from app.data.boe_ids import BOE_BY_ID, last_weekday_of_next_month
from app.data.macro_catalog import BY_ID
from app.jobs import ingest_boe
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

CSV = "DATE,LPMAUYN\r\n30 Sep 2026,3309119\r\n31 Oct 2026,3314919\r\n"


def _client(text=CSV, status=200, seen=None):
    def handler(request: httpx.Request):
        if seen is not None:
            seen.append(request.url.params)
        return httpx.Response(status, text=text, headers={"content-type": "application/csv"})

    return BoeClient(transport=httpx.MockTransport(handler), sleep=lambda _s: None)


def test_the_request_names_the_series_and_the_start():
    seen: list = []
    client = _client(seen=seen)
    assert client.series("LPMAUYN", date(1990, 1, 1)) == [
        (date(2026, 9, 1), 3309119.0),
        (date(2026, 10, 1), 3314919.0),
    ]
    assert seen[0]["SeriesCodes"] == "LPMAUYN" and seen[0]["Datefrom"] == "01/Jan/1990"


def test_a_refusal_stops_the_client_for_the_run():
    client = _client("", 403)
    with pytest.raises(BoeError):
        client.series("LPMAUYN", date(1990, 1, 1))
    with pytest.raises(BoeError):
        client.series("LPMAUYN", date(1990, 1, 1))


def test_money_is_dated_the_last_weekday_of_the_month_after():
    assert last_weekday_of_next_month(date(2026, 10, 1)) == date(2026, 11, 30)
    assert last_weekday_of_next_month(date(2026, 11, 1)) == date(2026, 12, 31)
    assert last_weekday_of_next_month(date(2026, 12, 1)) == date(2027, 1, 29)  # 31 Jan is a Sunday


def test_ingest_stores_m4_with_its_release_dates(db_session):
    results = ingest_boe.ingest(
        _client(), db_session, ["BOE_LPMAUYN", "UNRATE"], today=date(2026, 12, 16)
    )
    assert results[0].rows == 2 and results[1].error == "not a Bank of England series"
    store = MacroStore(db_session)
    assert store.get_series("BOE_LPMAUYN").source_name == "Bank of England"
    assert [v.value for v in store.as_of("BOE_LPMAUYN", date(2026, 11, 15))] == [3309119.0]


def test_catalog_lists_m4_as_the_uk_money_supply():
    from app.data.indicator_concepts import SERIES_CONCEPTS

    entry = BY_ID["BOE_LPMAUYN"]
    assert entry.source == "boe" and entry.country == "GB" and entry.change == "pct"
    assert SERIES_CONCEPTS[("GB", "BOE_LPMAUYN")] == "money_supply"
    assert BOE_BY_ID["BOE_LPMAUYN"].code == "LPMAUYN"
