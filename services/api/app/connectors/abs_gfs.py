"""ABS Government Finance Statistics, Annual (cat. 5512.0): the annual Excel tables.

Licence read 18 Dec 2026: Creative Commons Attribution 4.0 for all ABS website material, so use
in a paid product needs attribution to the ABS (see `app/connectors/abs_api.py`). The statistics
are published once a year, in April, as one Excel workbook per table group
(`55120DO<code>_<financial year>`). Three layouts hold the releases from 2007-08 (read 19 Dec
2026): `.xlsx` on the current ABS site from 2020-21, `.xls` there for 2017-18 to 2019-20, and the
archived 5512.0 pages for 2007-08 to 2016-17, whose download links redirect to
ausstats.abs.gov.au (also the ABS). Each release holds ten years of its time-series tables and one
as-at date (30 June) in its balance-sheet matrices, so a long history is built from several
releases (rule 33), the newest release's value winning for a year. This reads only labelled rows,
never fixed positions, and a missing table or row is an error, not an empty series.
"""

import io
import re
from dataclasses import dataclass
from datetime import date
from typing import Any

import openpyxl
import xlrd

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://www.abs.gov.au"
NEW_PATH = "/statistics/economy/government/government-finance-statistics-annual/{fy}/{file}"
ARCHIVE_PAGE = "/AUSSTATS/abs@.nsf/DetailsPage/5512.0{fy}"
ARCHIVE_HOST = "https://www.ausstats.abs.gov.au"
FIRST_RELEASE = 2007  # financial year 2007-08: the oldest release with the Commonwealth tables
XLSX_FROM = 2020  # releases from 2020-21 are .xlsx and carry the debt matrices (tables 14 to 16)
ARCHIVE_TO = 2016  # releases up to 2016-17 are on the archived pages
_YEAR = re.compile(r"^(\d{4})-(\d{2}|\d{4})$")
_RELEASED = re.compile(r"Released at .*? (\d{1,2}) ([A-Za-z]+) (\d{4})")
_NAMES = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_MONTHS = {m: i for i, m in enumerate(_NAMES, 1)}
_XLSX_MAGIC = b"PK"


class GfsError(SourceError):
    source = "abs-gfs"


@dataclass(frozen=True)
class GfsWorkbook:
    fy: str  # financial year of the release, "2024-25"
    released: date
    sheets: dict[str, list[tuple[Any, ...]]]  # sheet title (cell A4) -> rows


def fy_start(label: str) -> date:
    """The first day of a financial year: 2024-25 (or 1999-2000) -> 2024-07-01."""
    m = _YEAR.match(str(label).strip())
    if not m:
        raise GfsError(f"not a financial year: {label!r}")
    return date(int(m.group(1)), 7, 1)


def release_fy(year: int) -> str:
    return f"{year}-{(year + 1) % 100:02d}"


def _norm(text: Any) -> str:
    return " ".join(str(text).split()).casefold()


def _read_rows(content: bytes) -> dict[str, list[tuple[Any, ...]]]:
    """Every sheet's rows, from an .xlsx or an older .xls workbook."""
    try:
        if content[:2] == _XLSX_MAGIC:
            book = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
            return {ws.title: list(ws.iter_rows(values_only=True)) for ws in book.worksheets}
        xls = xlrd.open_workbook(file_contents=content)
        return {
            sheet.name: [tuple(sheet.row_values(r)) for r in range(sheet.nrows)]
            for sheet in xls.sheets()
        }
    except Exception:
        raise GfsError("abs-gfs file is not a readable workbook") from None


def parse_workbook(content: bytes, fy: str) -> GfsWorkbook:
    sheets: dict[str, list[tuple[Any, ...]]] = {}
    released: date | None = None
    for name, rows in _read_rows(content).items():
        if name == "Contents":
            for row in rows[:8]:
                m = _RELEASED.search(" ".join(str(c) for c in row if c))
                if m and m.group(2)[:3].lower() in _MONTHS:
                    released = date(
                        int(m.group(3)), _MONTHS[m.group(2)[:3].lower()], int(m.group(1))
                    )
        elif len(rows) > 3 and rows[3] and rows[3][0]:
            sheets[" ".join(str(rows[3][0]).split())] = rows
    if released is None:
        raise GfsError("abs-gfs release date not found on the Contents sheet")
    return GfsWorkbook(fy, released, sheets)


def _sheet(book: GfsWorkbook, title: str) -> list[tuple[Any, ...]]:
    found = [rows for name, rows in book.sheets.items() if _norm(title) in _norm(name)]
    if len(found) != 1:
        raise GfsError(f"abs-gfs {book.fy}: expected one table '{title}', found {len(found)}")
    return found[0]


def _row(rows: list[tuple[Any, ...]], labels: tuple[str, ...]) -> tuple[Any, ...]:
    """The one row labelled with any of `labels` (the ABS renamed some rows between releases)."""
    wanted = {_norm(x) for x in labels}
    hits = [r for r in rows if r and r[0] is not None and _norm(r[0]) in wanted]
    if len(hits) != 1:
        raise GfsError(f"abs-gfs: expected one row {list(labels)}, found {len(hits)}")
    return hits[0]


def time_series(book: GfsWorkbook, table: str, labels: tuple[str, ...]) -> dict[date, float]:
    """One row of a time-series table: a value for each financial year in its header."""
    rows = _sheet(book, table)
    header = next(
        (r for r in rows if any(isinstance(c, str) and _YEAR.match(c.strip()) for c in r[1:])), None
    )
    if header is None:
        raise GfsError(f"abs-gfs {book.fy}: no financial-year header in '{table}'")
    values = _row(rows, labels)
    out: dict[date, float] = {}
    for column, cell in enumerate(header):
        if (
            isinstance(cell, str)
            and _YEAR.match(cell.strip())
            and isinstance(values[column], int | float)
        ):
            out[fy_start(cell)] = float(values[column])
    if not out:
        raise GfsError(f"abs-gfs {book.fy}: no values in {list(labels)}")
    return out


def snapshot(book: GfsWorkbook, table: str, labels: tuple[str, ...], column: str) -> float:
    """One value of a balance-sheet matrix (as at 30 June of the release year): the column whose
    heading starts with `column`, on the row `labels`."""
    rows = _sheet(book, table)
    want = _norm(column)
    header = next(
        (
            r
            for r in rows
            if r and any(isinstance(c, str) and _norm(c).startswith(want) for c in r[1:])
        ),
        None,
    )
    if header is None:
        raise GfsError(f"abs-gfs {book.fy}: no column '{column}' in '{table}'")
    index = next(
        i for i, c in enumerate(header) if i and isinstance(c, str) and _norm(c).startswith(want)
    )
    value = _row(rows, labels)[index]
    if not isinstance(value, int | float):
        raise GfsError(f"abs-gfs {book.fy}: {list(labels)} has no value in '{column}'")
    return float(value)


class GfsClient(HttpSource):
    source = "abs-gfs"
    min_interval = 1.0
    error = GfsError

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(BASE_URL, **kwargs)
        self._client.follow_redirects = True  # archived downloads redirect within the ABS
        self._cache: dict[tuple[str, str], GfsWorkbook | None] = {}

    def workbook(self, fy: str, code: str) -> GfsWorkbook | None:
        """The release's workbook, or None when the ABS has no such file (not published yet)."""
        key = (fy, code)
        if key not in self._cache:
            self._cache[key] = self._fetch(fy, code)
        return self._cache[key]

    def _fetch(self, fy: str, code: str) -> GfsWorkbook | None:
        year, compact = int(fy[:4]), fy[:4] + fy[5:]
        try:
            if year >= XLSX_FROM:
                paths = [NEW_PATH.format(fy=fy, file=f"55120DO{code}_{compact}.xlsx")]
            elif year > ARCHIVE_TO:
                paths = [
                    NEW_PATH.format(fy=fy, file=f"55120{d}{code}_{compact}.xls")
                    for d in ("DO", "do")
                ]
            else:
                paths = [self._archive_link(fy, code, compact)]
            for path in paths:
                try:
                    res = self.get(path, {}, f"gfs-{code}-{compact}")
                except GfsError as exc:
                    if "404" in str(exc):
                        continue
                    raise
                return parse_workbook(res.content, fy)
        except GfsError as exc:
            if "no archive link" in str(exc):
                return None
            raise
        return None

    def _archive_link(self, fy: str, code: str, compact: str) -> str:
        """The file's direct address, from the archived page's own download link (the link's
        redirect chain ends at `ausstats.abs.gov.au/.../<id>/$File/<file>`)."""
        page = self.get(ARCHIVE_PAGE.format(fy=fy), {}, f"gfs-page-{compact}").text
        name = f"55120do{code}_{compact}.xls"
        found = re.search(
            rf"log\?openagent&{name}&5512\.0&Data(?: |%20)Cubes&([0-9A-F]+)&", page, re.I
        )
        if not found:
            raise GfsError(f"abs-gfs {fy}: no archive link for table {code}")
        return f"{ARCHIVE_HOST}/ausstats/subscriber.nsf/0/{found.group(1)}/$File/{name}"
