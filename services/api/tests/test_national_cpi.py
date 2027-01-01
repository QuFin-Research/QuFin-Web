"""Moldova's and Nigeria's consumer prices from their own publishers."""

from datetime import date

import httpx
import pytest

from app.connectors.cbn import CbnClient, CbnError, parse_inflation
from app.connectors.statmd import StatmdClient, StatmdError, parse_table
from app.data.macro_catalog import BY_ID
from app.data.national_cpi_ids import NATIONAL_CPI
from app.jobs import ingest_national
from app.jobs.probe import source_of
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

RATE = "corresponding month of the previous year=100"
INDEX = "December 1993=100"


def table(column: str, rows: list[tuple[int, int, str]]) -> dict:
    return {
        "columns": [{"text": "Group"}, {"text": f"Consumer price indices, {column}"}],
        "data": [{"key": ["0", str(y), f"{m:02d}"], "values": [v]} for y, m, v in rows],
    }


def test_months_not_yet_published_are_left_out():
    body = table(RATE, [(2026, 11, "111.5"), (2026, 12, ".")])
    assert parse_table(body, RATE) == [(date(2026, 11, 1), 111.5)]


def test_a_table_holding_something_else_is_refused():
    with pytest.raises(StatmdError):
        parse_table(table(INDEX, [(2026, 11, "111.5")]), RATE)


def test_a_repeated_month_with_two_figures_is_refused():
    row = {"tyear": 2026, "tmonth": 11, "allItemsYearOn": "13.92"}
    assert parse_inflation([row, row]) == [(date(2026, 11, 1), 13.92)]
    with pytest.raises(CbnError):
        parse_inflation([row, {**row, "allItemsYearOn": "14"}])
    with pytest.raises(CbnError):
        parse_inflation([])


def test_both_clients_name_themselves_and_stop_on_a_refusal():
    for make, call, error in (
        (CbnClient, lambda c: c.headline_inflation(), CbnError),
        (StatmdClient, lambda c: c.published_rate(), StatmdError),
    ):
        seen: list[httpx.Request] = []

        def answer(request: httpx.Request, seen: list[httpx.Request] = seen) -> httpx.Response:
            seen.append(request)
            return httpx.Response(403)

        client = make(transport=httpx.MockTransport(answer), sleep=lambda _s: None)
        for _ in range(2):
            with pytest.raises(error):
                call(client)
        assert len(seen) == 1 and seen[0].headers["User-Agent"].startswith("QuFin")


def test_moldova_takes_the_published_rate_and_works_out_only_what_precedes_it(db_session):  # noqa: F811
    def answer(request: httpx.Request) -> httpx.Response:
        if "PRE012600" in str(request.url):
            return httpx.Response(200, json=table(RATE, [(2000, 1, "150"), (2000, 2, "140")]))
        rows = [(1998, 12, "100"), (1999, 12, "120")]
        return httpx.Response(200, json=table(INDEX, rows))

    client = StatmdClient(transport=httpx.MockTransport(answer), sleep=lambda _s: None)
    got = ingest_national.moldova_observations(client, MacroStore(db_session), date(1990, 1, 1))
    assert got == [(date(1999, 12, 1), 20.0), (date(2000, 1, 1), 50.0), (date(2000, 2, 1), 40.0)]


def test_each_series_is_in_the_catalog_and_dated_late():
    for spec in NATIONAL_CPI:
        assert BY_ID[spec.id].source == spec.source == source_of(spec.id)
        assert BY_ID[spec.id].country == spec.country
    nigeria = NATIONAL_CPI[1]
    assert ingest_national.sg_release(nigeria, date(2026, 11, 1)) == date(2026, 12, 18)
