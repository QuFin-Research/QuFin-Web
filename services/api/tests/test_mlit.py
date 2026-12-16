"""Japan MLIT real estate price index: page links, workbook parsing, release dates."""

from datetime import date

import pytest

from app.connectors.mlit import (
    COMMERCIAL_HEADER,
    RESIDENTIAL_HEADER,
    MlitError,
    latest_files,
    parse_commercial,
    parse_residential,
)
from app.data.mlit_ids import LATE_RELEASE, quarter_release, release

PAGE = (
    '<a href="/old.xlsx">x</a>最新データ <a href="/totikensangyo/content/1.xlsx">Excel</a>'
    '<a href="/common/2.xlsx">Excel</a><a href="/common/3.xlsx">Excel</a>'
)


def test_the_latest_workbooks_are_the_first_two_links_of_the_latest_data_table():
    assert latest_files(PAGE) == ("/totikensangyo/content/1.xlsx", "/common/2.xlsx")
    with pytest.raises(MlitError):
        latest_files("<html>moved</html>")


def test_residential_rows_are_dated_by_their_excel_serial_and_headers_are_required():
    rows = [
        [None, RESIDENTIAL_HEADER, "change"],
        ["39539", "107.92", None],  # 2008-04-01
        ["46235", "148.99", "2.34"],  # 2026-08-01
        [None, None, None],
    ]
    assert parse_residential(rows) == [(date(2008, 4, 1), 107.92), (date(2026, 8, 1), 148.99)]
    with pytest.raises(MlitError):
        parse_residential([["39539", "107.92"]])


def test_commercial_quarters_are_dated_at_their_first_month():
    rows = [
        [None, None, COMMERCIAL_HEADER],
        ["2008", "2", "120.45", None],
        ["2026", "2", "150.24", "3.56"],
        ["note", None, None],
    ]
    assert parse_commercial(rows) == [(date(2008, 4, 1), 120.45), (date(2026, 4, 1), 150.24)]
    with pytest.raises(MlitError):
        parse_commercial([["2008", "2", "120"]])


def test_release_dates_follow_the_month_end_rule_and_the_december_catch_up():
    assert release(date(2026, 3, 1)) == date(2026, 6, 1)  # 31 May is a Sunday: next weekday
    assert release(date(2026, 4, 1)) == date(2026, 6, 30)
    assert quarter_release(date(2026, 1, 1)) == LATE_RELEASE
    assert quarter_release(date(2025, 10, 1)) == date(2026, 3, 2)  # 28 Feb is a Saturday
    assert release(date(2026, 8, 1)) == LATE_RELEASE
