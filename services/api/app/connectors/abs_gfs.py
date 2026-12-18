"""ABS Government Finance Statistics, Annual (cat. 5512.0): the annual Excel tables.

Licence read 18 Dec 2026: Creative Commons Attribution 4.0 for all ABS website material, so use
in a paid product needs attribution to the ABS (see `app/connectors/abs_api.py`). The statistics
are published once a year, in April, as one Excel workbook per table group
(`55120DO<code>_<financial year>.xlsx`, `.xls` before 2020-21). Each release holds ten years of
its time-series tables and one as-at date (30 June) in its balance-sheet matrices, so a longer
history is built from several releases (rule 33). This reads only labelled rows, never fixed
positions, and a missing table or row is an error, not an empty series.
"""

import io
import re
from dataclasses import dataclass
from datetime import date
from typing import Any

import openpyxl

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://www.abs.gov.au"
PATH = "/statistics/economy/government/government-finance-statistics-annual/{fy}/{file}"
FIRST_RELEASE = 2020  # financial year 2020-21: the first release with the summary tables
_YEAR = re.compile(r"^(\d{4})-(\d{2})$")
_RELEASED = re.compile(r"Released at .*? (\d{1,2}) ([A-Za-z]+) (\d{4})")
_MONTHS = {m: i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August", "September",
     "October", "November", "December"], 1)}  # fmt: skip


class GfsError(SourceError):
    source = "abs-gfs"


@dataclass(frozen=True)
class GfsWorkbook:
    fy: str  # financial year of the release, "2024-25"
    released: date
    sheets: dict[str, list[tuple[Any, ...]]]  # sheet title (cell A4) -> rows


def fy_start(label: str) -> date:
    """The first day of a financial year: 2024-25 -> 2024-07-01."""
    m = _YEAR.match(label.strip())
    if not m:
        raise GfsError(f"not a financial year: {label!r}")
    return date(int(m.group(1)), 7, 1)


def release_fy(year: int) -> str:
    return f"{year}-{(year + 1) % 100:02d}"


def parse_workbook(content: bytes, fy: str) -> GfsWorkbook:
    try:
        book = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception:
        raise GfsError("abs-gfs file is not a readable workbook") from None
    sheets: dict[str, list[tuple[Any, ...]]] = {}
    released: date | None = None
    for ws in book.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        if ws.title == "Contents":
            for row in rows[:8]:
                m = _RELEASED.search(" ".join(str(c) for c in row if c))
                if m and m.group(2) in _MONTHS:
                    released = date(int(m.group(3)), _MONTHS[m.group(2)], int(m.group(1)))
        elif len(rows) > 3 and rows[3] and rows[3][0]:
            sheets[" ".join(str(rows[3][0]).split())] = rows
    if released is None:
        raise GfsError("abs-gfs release date not found on the Contents sheet")
    return GfsWorkbook(fy, released, sheets)


def _sheet(book: GfsWorkbook, title: str) -> list[tuple[Any, ...]]:
    found = [rows for name, rows in book.sheets.items() if title.lower() in name.lower()]
    if len(found) != 1:
        raise GfsError(f"abs-gfs {book.fy}: expected one table '{title}', found {len(found)}")
    return found[0]


def _row(rows: list[tuple[Any, ...]], label: str) -> tuple[Any, ...]:
    hits = [r for r in rows if r and r[0] is not None and " ".join(str(r[0]).split()) == label]
    if len(hits) != 1:
        raise GfsError(f"abs-gfs: expected one row '{label}', found {len(hits)}")
    return hits[0]


def time_series(book: GfsWorkbook, table: str, label: str) -> dict[date, float]:
    """One row of a time-series table: a value for each financial year in its header."""
    rows = _sheet(book, table)
    header = next(
        (r for r in rows if any(isinstance(c, str) and _YEAR.match(c.strip()) for c in r[1:])), None
    )
    if header is None:
        raise GfsError(f"abs-gfs {book.fy}: no financial-year header in '{table}'")
    values = _row(rows, label)
    out: dict[date, float] = {}
    for column, cell in enumerate(header):
        if (
            isinstance(cell, str)
            and _YEAR.match(cell.strip())
            and isinstance(values[column], int | float)
        ):
            out[fy_start(cell)] = float(values[column])
    if not out:
        raise GfsError(f"abs-gfs {book.fy}: no values in '{label}'")
    return out


def snapshot(book: GfsWorkbook, table: str, label: str, column: str) -> float:
    """One value of a balance-sheet matrix (as at 30 June of the release year): the column whose
    heading starts with `column`, on the row `label`."""
    rows = _sheet(book, table)
    header = next(
        (
            r
            for r in rows
            if r
            and any(isinstance(c, str) and " ".join(c.split()).startswith(column) for c in r[1:])
        ),
        None,
    )
    if header is None:
        raise GfsError(f"abs-gfs {book.fy}: no column '{column}' in '{table}'")
    index = next(
        i
        for i, c in enumerate(header)
        if i and isinstance(c, str) and " ".join(c.split()).startswith(column)
    )
    value = _row(rows, label)[index]
    if not isinstance(value, int | float):
        raise GfsError(f"abs-gfs {book.fy}: '{label}' has no value in '{column}'")
    return float(value)


class GfsClient(HttpSource):
    source = "abs-gfs"
    min_interval = 1.0
    error = GfsError

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(BASE_URL, **kwargs)

    def workbook(self, fy: str, code: str) -> GfsWorkbook | None:
        """The release's workbook, or None when the ABS has not published that year yet."""
        compact = fy[:4] + fy[5:]
        path = PATH.format(fy=fy, file=f"55120DO{code}_{compact}.xlsx")
        try:
            res = self.get(path, {}, f"gfs-{code}-{compact}")
        except GfsError as exc:
            if "404" in str(exc):
                return None
            raise
        return parse_workbook(res.content, fy)
