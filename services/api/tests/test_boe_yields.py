"""Bank of England gilt yield curve: the xlsx reader, the spot sheet, range reads and ingest."""

# ruff: noqa: F811

import io
import zipfile
from datetime import date

import httpx
import pytest

from app.connectors import boe_yields
from app.connectors.boe_yields import BoeYieldClient, BoeYieldError, spot_column
from app.connectors.xlsx_lite import XlsxError, excel_date, read_rows
from app.data.boe_ids import BOE_BY_ID, next_business_day
from app.data.macro_catalog import BY_ID
from app.jobs import ingest_boe
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def workbook(rows, sheet="3. spot, short end", extra=""):
    """A minimal .xlsx: one sheet, text cells as shared strings, numbers as numbers."""
    strings: list[str] = []
    out = []
    for r, row in enumerate(rows, 1):
        cells = []
        for c, value in enumerate(row):
            ref = f"{chr(65 + c)}{r}"
            if value is None:
                continue
            if isinstance(value, str):
                strings.append(value)
                cells.append(f'<c r="{ref}" t="s"><v>{len(strings) - 1}</v></c>')
            else:
                cells.append(f'<c r="{ref}"><v>{value}</v></c>')
        out.append(f'<row r="{r}">{"".join(cells)}</row>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(
            "xl/workbook.xml",
            f'{extra}<workbook xmlns="{_MAIN}" xmlns:r="{_REL}"><sheets>'
            f'<sheet name="{sheet}" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>',
        )
        z.writestr(
            "xl/sharedStrings.xml",
            f'<sst xmlns="{_MAIN}">{"".join(f"<si><t>{s}</t></si>" for s in strings)}</sst>',
        )
        z.writestr(
            "xl/worksheets/sheet1.xml",
            f'<worksheet xmlns="{_MAIN}"><sheetData>{"".join(out)}</sheetData></worksheet>',
        )
    return buf.getvalue()


ROWS = [
    ["months:", 1, 24, 25],
    ["years:", 0.08, 2.0, 2.08],
    [46357, None, 4.25, 4.3],  # 1 Dec 2026
    [46358, None, None, 4.4],  # no 2-year value that day
    [46359, None, 4.5, 4.5],
]


def test_the_reader_gives_cell_text_by_column_and_skips_gaps():
    rows = list(read_rows(io.BytesIO(workbook(ROWS)), "3. spot, short end"))
    assert rows[0] == ["months:", "1", "24", "25"]
    assert rows[3] == ["46358", None, None, "4.4"]
    assert excel_date("46357") == date(2026, 12, 1)


def test_a_workbook_with_a_dtd_is_refused():
    with pytest.raises(XlsxError):
        list(
            read_rows(
                io.BytesIO(workbook(ROWS, extra="<!DOCTYPE x [<!ENTITY a 'b'>]>")),
                "3. spot, short end",
            )
        )


def test_the_two_year_column_is_found_by_its_months_and_blank_days_are_skipped():
    out = spot_column(workbook(ROWS), 24)
    assert out == [(date(2026, 12, 1), 4.25), (date(2026, 12, 3), 4.5)]


def test_the_ten_year_column_comes_from_the_full_curve_in_years():
    rows = [["Maturity"], ["years:", 0.5, 2, 10], [46357, 4.3, 4.7, 5.1], [46358, 4.3, 4.7, None]]
    book = workbook(rows, sheet="4. spot curve")
    assert spot_column(book, 120) == [(date(2026, 12, 1), 5.1)]
    with pytest.raises(BoeYieldError):
        spot_column(book, 24)  # the two-year point is read from the short-end sheet only


def test_a_workbook_without_the_curve_sheet_or_the_maturity_is_an_error():
    with pytest.raises(BoeYieldError):
        spot_column(workbook(ROWS, sheet="info"), 24)
    with pytest.raises(BoeYieldError):
        spot_column(workbook(ROWS), 30)


def zip_of(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


def served(archive: bytes, latest: bytes, calls=None):
    def handler(request: httpx.Request):
        data = archive if request.url.path.endswith("glcnominalddata.zip") else latest
        spec = request.headers.get("range")
        if calls is not None:
            calls.append(spec)
        if spec is None:
            return httpx.Response(200, content=data)
        lo, _, hi = spec.removeprefix("bytes=").partition("-")
        start = len(data) - int(hi) if lo == "" else int(lo)
        end = len(data) - 1 if lo == "" or not hi else min(int(hi), len(data) - 1)
        return httpx.Response(
            206,
            content=data[start : end + 1],
            headers={"content-range": f"bytes {start}-{end}/{len(data)}"},
        )

    return BoeYieldClient(transport=httpx.MockTransport(handler), sleep=lambda _s: None)


def books():
    old = workbook([["months:", 24], ["years:", 2.0], [28856, 11.0], [28857, 11.1]])
    new = workbook(ROWS)
    archive = zip_of(
        {
            "GLC Nominal daily data_1979 to 1984.xlsx": old,
            "GLC Nominal daily data_2025 to present.xlsx": new,
        }
    )
    latest = zip_of(
        {boe_yields.LATEST_MEMBER: workbook([["months:", 24], [46359, 4.6], [46360, 4.7]])}
    )
    return archive, latest


def test_the_history_comes_from_the_archive_by_range_and_the_latest_file_wins_overlaps():
    archive, latest = books()
    calls: list = []
    got = served(archive, latest, calls).nominal_spot(24, date(1979, 1, 1))
    assert got[0] == (date(1979, 1, 1), 11.0)
    assert (date(2026, 12, 3), 4.6) in got and got[-1] == (date(2026, 12, 4), 4.7)
    assert any(c and c.startswith("bytes=") for c in calls)


def test_an_archive_that_ignores_range_requests_is_an_error():
    archive, latest = books()

    def handler(request: httpx.Request):
        return httpx.Response(200, content=archive if "glcnominal" in request.url.path else latest)

    client = BoeYieldClient(transport=httpx.MockTransport(handler), sleep=lambda _s: None)
    with pytest.raises(BoeYieldError):
        client.nominal_spot(24, date(1979, 1, 1))


def test_ingest_stores_the_two_year_yield_as_a_daily_series_released_the_next_business_day(
    db_session,
):
    archive, latest = books()
    from app.connectors.boe import BoeClient

    plain = BoeClient(transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    results = ingest_boe.ingest(
        plain,
        db_session,
        ["BOE_GLC_NOM_2Y"],
        date(2026, 1, 1),
        today=date(2026, 12, 20),
        sleep=lambda _s: None,
        yields=served(archive, latest),
    )
    assert results[0].error is None and results[0].rows == 3
    series = MacroStore(db_session).get_series("BOE_GLC_NOM_2Y")
    assert series.frequency == "Daily" and series.country == "GB"
    entry = BY_ID["BOE_GLC_NOM_2Y"]
    assert entry.source == "boe" and entry.change == "diff"
    assert BOE_BY_ID["BOE_GLC_NOM_2Y"].concept == "yield_2y"


def test_a_daily_curve_is_released_the_next_business_day():
    assert next_business_day(date(2026, 12, 17)) == date(2026, 12, 18)
    assert next_business_day(date(2026, 12, 18)) == date(2026, 12, 21)  # Friday to Monday
