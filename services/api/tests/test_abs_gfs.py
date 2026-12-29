"""ABS Government Finance Statistics workbooks: labelled rows, release dates, several releases."""

import io
from datetime import date

import openpyxl
import pytest

from app.connectors import abs_gfs
from app.connectors.abs_gfs import GfsError, GfsWorkbook
from app.data.au_ids import ABS_SERIES, GfsSpec
from app.jobs.ingest_au import gfs_observations


def workbook(rows_by_title: dict[str, list[list[object]]], released: str = "Tue 21 April 2026"):
    book = openpyxl.Workbook()
    contents = book.active
    contents.title = "Contents"
    contents.append(["Australian Bureau of Statistics"])
    contents.append(["55120DO094_202425 Government Finance Statistics, Australia, 2024-25"])
    contents.append([f"Released at 11:30 am (Canberra time) {released}"])
    for i, (title, rows) in enumerate(rows_by_title.items(), 1):
        ws = book.create_sheet(f"Table_{i}")
        ws.append(["ABS"])
        ws.append(["55120DO094"])
        ws.append(["Released"])
        ws.append([title])
        for row in rows:
            ws.append(row)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


SERIES = {
    "Table 7 Time series, general government sector, Commonwealth government": [
        [None, "2022-23", "2023-24", "2024-25"],
        [None, "$m", "$m", "$m"],
        ["GFS net lending(+)/borrowing(-)", 21335, 10619, -21082],
    ],
    "Table 16 Matrix of net public sector debt as a percentage of GDP": [
        [None, "National \ngeneral government", "Total state general government"],
        [None, "As at 30 June 2025", "As at 30 June 2025"],
        ["L1", 26.0, 12.5],
        ["L2", 23.55, 11.8],
    ],
}


def test_a_time_series_row_has_a_value_for_each_financial_year():
    book = abs_gfs.parse_workbook(workbook(SERIES), "2024-25")
    assert book.released == date(2026, 4, 21)
    values = abs_gfs.time_series(
        book,
        "Time series, general government sector, Commonwealth",
        ("GFS net lending(+)/borrowing(-)",),
    )
    assert values == {
        date(2022, 7, 1): 21335.0,
        date(2023, 7, 1): 10619.0,
        date(2024, 7, 1): -21082.0,
    }


def test_a_matrix_value_is_found_by_its_row_and_column_heading_not_its_position():
    book = abs_gfs.parse_workbook(workbook(SERIES), "2024-25")
    assert (
        abs_gfs.snapshot(book, "as a percentage of GDP", ("L2",), "National general government")
        == 23.55
    )
    assert abs_gfs.snapshot(book, "as a percentage of GDP", ("L2",), "Total state") == 11.8


def test_a_missing_table_row_or_column_is_an_error_not_an_empty_series():
    book = abs_gfs.parse_workbook(workbook(SERIES), "2024-25")
    with pytest.raises(GfsError, match="expected one table"):
        abs_gfs.time_series(book, "No such table", ("x",))
    with pytest.raises(GfsError, match="expected one row"):
        abs_gfs.time_series(book, "Commonwealth government", ("GFS revenue",))
    with pytest.raises(GfsError, match="no column"):
        abs_gfs.snapshot(book, "as a percentage of GDP", ("L2",), "Territory")


def test_a_file_that_is_not_a_workbook_or_has_no_release_date_is_an_error():
    with pytest.raises(GfsError, match="not a readable workbook"):
        abs_gfs.parse_workbook(b"<html>not found</html>", "2024-25")
    with pytest.raises(GfsError, match="release date"):
        abs_gfs.parse_workbook(workbook(SERIES, released="soon"), "2024-25")


def test_financial_years_start_on_1_july():
    assert abs_gfs.fy_start("2024-25") == date(2024, 7, 1)
    assert abs_gfs.release_fy(2024) == "2024-25" and abs_gfs.release_fy(2099) == "2099-00"
    with pytest.raises(GfsError):
        abs_gfs.fy_start("2024")


class _Releases:
    """Two releases: a revised time series in the new one, an older year only in the old one."""

    def workbook(self, fy: str, code: str):
        if fy == "2024-25":
            rows = {"Time series Commonwealth": [[None, "2023-24", "2024-25"], ["Net", 11.0, 20.0]]}
            return GfsWorkbook(fy, date(2026, 4, 21), _sheets(rows))
        if fy == "2023-24":
            rows = {"Time series Commonwealth": [[None, "2022-23", "2023-24"], ["Net", 5.0, 10.0]]}
            return GfsWorkbook(fy, date(2025, 5, 23), _sheets(rows))
        return None  # not published


def _sheets(rows):
    return {title: [[], [], [], [title], *body] for title, body in rows.items()}


def test_the_newest_release_wins_and_each_value_carries_its_own_release_date():
    spec = GfsSpec("094", "Time series Commonwealth", ("Net",), first=2023)
    observations, released = gfs_observations(_Releases(), (spec,), date(2026, 12, 19))
    assert observations == [
        (date(2022, 7, 1), 5.0),
        (date(2023, 7, 1), 11.0),
        (date(2024, 7, 1), 20.0),
    ]
    assert released[date(2022, 7, 1)] == date(2025, 5, 23)  # only the older release has it
    assert released[date(2023, 7, 1)] == date(2026, 4, 21)  # revised in the newer one


def test_no_published_release_is_an_error():
    class Nothing:
        def workbook(self, fy, code):
            return None

    with pytest.raises(GfsError, match="no annual release"):
        gfs_observations(Nothing(), (GfsSpec("094", "t", ("r",), first=2023),), date(2026, 12, 19))


def test_the_government_finance_series_are_annual_and_point_at_a_table():
    gfs = [s for s in ABS_SERIES if s.gfs]
    assert {s.id for s in gfs} == {
        "ABS_GFS_NET_LENDING",
        "ABS_GFS_INTEREST_EXPENSE",
        "ABS_GFS_GROSS_DEBT",
        "ABS_GFS_DEBT_SECURITIES",
        "ABS_GFS_NET_DEBT_GDP",
    }
    assert all(
        s.frequency == "Annual" and s.gfs and all(g.table and g.rows for g in s.gfs) for s in gfs
    )


def test_a_renamed_row_is_found_under_either_name_and_a_series_can_span_two_tables():
    rows = {
        "Table 1 Operating": [[None, "1999-2000", "2000-01"], ["Other interest expenses", 1, 2]]
    }
    book = GfsWorkbook("2008-09", date(2010, 4, 27), _sheets(rows))
    names = ("Interest expenses n.e.c.", "Other interest expenses")
    assert abs_gfs.time_series(book, "Operating", names) == {
        date(1999, 7, 1): 1.0,
        date(2000, 7, 1): 2.0,
    }
    gross = next(s for s in ABS_SERIES if s.id == "ABS_GFS_GROSS_DEBT")
    old, new = gross.gfs
    assert old.last == 2016 and new.first == 2020  # 2017-18 to 2019-20 have no combined debt line


def test_release_dates_read_in_every_layout_the_abs_has_used():
    long = workbook(SERIES, released="Tue 21 April 2026")
    short = workbook(SERIES, released="Tues 14 Apr 2009")
    assert abs_gfs.parse_workbook(long, "2024-25").released == date(2026, 4, 21)
    assert abs_gfs.parse_workbook(short, "2007-08").released == date(2009, 4, 14)
    assert abs_gfs.fy_start("1999-2000") == date(1999, 7, 1)
