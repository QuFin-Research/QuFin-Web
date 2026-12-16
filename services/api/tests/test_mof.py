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


from app.connectors.mof import parse_iip  # noqa: E402
from app.data.mof_ids import iip_release  # noqa: E402

IIP_ROWS = [
    [None, None, None, None, None, "Net position"],  # a header row: no year, no month
    [None, "2015/", "3", "month", None, "331886.25"],
    [None, None, "6", None, None, "330000.5"],
    [None, "2016/", "3", None, None, "340000"],
    ["note", None, None, None, None, None],
]


def test_the_investment_position_rows_carry_the_year_from_the_march_row():
    assert parse_iip(IIP_ROWS) == [
        (date(2015, 1, 1), 331886.25),
        (date(2015, 4, 1), 330000.5),
        (date(2016, 1, 1), 340000.0),
    ]
    with pytest.raises(MofError):
        parse_iip([["nothing"]])


def test_the_position_is_dated_the_10th_three_months_after_the_quarter():
    assert iip_release(date(2026, 7, 1)) == date(2026, 12, 10)  # September 2026
    assert iip_release(date(2026, 10, 1)) == date(2027, 3, 10)  # December 2026
    assert iip_release(date(2026, 1, 1)) == date(2026, 6, 10)  # March 2026


from app.connectors.mof import parse_bop_monthly  # noqa: E402
from app.data.mof_ids import bop_release  # noqa: E402

BOP = (
    "Title,,,,,\n"
    ',1月,1996,Jan,"5,370","2,191"\n'
    ',2月,,Feb,"6,407","-2,963"\n'
    ',1月,1997,Jan,"6,947",-\n'
    ',9月(P),,Sep(P),"18,177","-12,526"\n'
    "(note),,,,,\n"
)


def test_the_monthly_balance_table_carries_the_year_and_reads_preliminary_months():
    assert parse_bop_monthly(BOP, 5) == [
        (date(1996, 1, 1), 2191.0),
        (date(1996, 2, 1), -2963.0),
        (date(1997, 9, 1), -12526.0),  # the year of the last January row carries on
    ]
    with pytest.raises(MofError):
        parse_bop_monthly("nothing", 5)


def test_a_months_balance_of_payments_is_dated_the_12th_two_months_later():
    assert bop_release(date(2026, 9, 1)) == date(2026, 11, 12)
    assert bop_release(date(2026, 11, 1)) == date(2027, 1, 12)
