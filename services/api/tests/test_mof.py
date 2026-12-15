"""Japan Ministry of Finance JGB yields: parsing, merge of history and current month, ingest."""

# ruff: noqa: F811

from datetime import date

import httpx
import pytest

from app.connectors.mof import MofClient, MofError, parse_table
from app.data.macro_catalog import BY_ID
from app.data.mof_ids import MOF_BY_ID, next_business_day
from app.jobs import ingest_mof
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

HISTORY = (
    "Interest Rate,,,(Unit : %)\n"
    "Date,1Y,2Y,10Y\n"
    "1974/9/24,10.327,9.362,-\n"
    "2026/11/30,1.685,1.804,2.71\n"
)
CURRENT = (
    "Interest Rate (December 2026),,,(Unit : %)\n"
    "Date,1Y,2Y,10Y\n"
    "2026/12/1,1.678,1.81,2.724\n"
    ",,,\n"
    '"  If you cannot download the latest csv data, please clear the cache",,,\n'
)


def client(history=HISTORY, current=CURRENT, status=200):
    def handler(request: httpx.Request):
        text = history if "historical" in request.url.path else current
        return httpx.Response(status, text=text)

    return MofClient(transport=httpx.MockTransport(handler), sleep=lambda _s: None)


def test_a_column_is_read_skipping_dashes_blank_lines_and_the_cache_note():
    assert parse_table(HISTORY, "10Y") == [(date(2026, 11, 30), 2.71)]
    assert parse_table(CURRENT, "2Y") == [(date(2026, 12, 1), 1.81)]


def test_a_missing_column_or_header_is_an_error():
    with pytest.raises(MofError):
        parse_table(HISTORY, "5Y")
    with pytest.raises(MofError):
        parse_table("nothing here", "2Y")


def test_history_and_the_current_month_are_merged_and_cut_at_the_start():
    got = client().jgb_yield("2Y", date(1990, 1, 1))
    assert got == [(date(2026, 11, 30), 1.804), (date(2026, 12, 1), 1.81)]
    assert client().jgb_yield("2Y", date(1970, 1, 1))[0] == (date(1974, 9, 24), 9.362)


def test_a_refusal_is_an_error():
    with pytest.raises(MofError):
        client(status=403).jgb_yield("2Y", date(1990, 1, 1))


def test_ingest_stores_the_two_year_yield_released_the_next_business_day(db_session):
    results = ingest_mof.ingest(
        client(), db_session, ["MOF_JGB_2Y"], date(1990, 1, 1), today=date(2026, 12, 2)
    )
    assert results[0].error is None and results[0].rows == 2
    meta = MacroStore(db_session).get_series("MOF_JGB_2Y")
    assert meta.frequency == "Daily" and meta.country == "JP"
    assert BY_ID["MOF_JGB_2Y"].source == "mof" and BY_ID["MOF_JGB_2Y"].change == "diff"
    assert MOF_BY_ID["MOF_JGB_2Y"].concept == "yield_2y"
    assert next_business_day(date(2026, 12, 4)) == date(2026, 12, 7)  # Friday to Monday
