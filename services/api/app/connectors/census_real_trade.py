"""US Census Bureau, real goods trade history (keyless workbooks).

`https://www.census.gov/foreign-trade/statistics/historical/realexp.xlsx` and `realimp.xlsx` (read
29 Dec 2026): one sheet, monthly from January 1994, chained 2017 dollars in millions, seasonally
adjusted, Census basis. A row holds a year, then `Jan.-Dec.` and the twelve months; months not yet
published are blank. The title, basis and adjustment are checked at each read. robots.txt asks for
3 seconds between requests (rule 28).
"""

import re
from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError
from app.connectors.spreadsheet import TableError, open_table

BASE_URL = "https://www.census.gov"
FOLDER = "/foreign-trade/statistics/historical/"
TITLES = {
    "realexp": "Real Exports of Goods by Principal End-Use Category",
    "realimp": "Real Imports of Goods by Principal End-Use Category",
}
BASIS = ("Seasonally Adjusted", "Chained (2017) Dollars")
TOTAL = "Total Census Basis (1)"
_MONTHS = (
    "january", "february", "march", "april", "may", "june", "july", "august", "september",
    "october", "november", "december",
)  # fmt: skip
_YEAR = re.compile(r"^(?:19|20)\d{2}$")


class CensusRealTradeError(SourceError):
    pass


def parse_workbook(data: bytes, title: str) -> list[tuple[date, float]]:
    """The total, oldest month first."""
    try:
        rows = [[(c or "").strip() for c in row] for row in open_table(data).rows()]
    except (TableError, KeyError) as exc:
        raise CensusRealTradeError(f"The real trade workbook could not be read: {exc}") from None
    first = next((i for i, r in enumerate(rows) if r and _YEAR.match(r[0])), len(rows))
    head = {cell for row in rows[:first] for cell in row}
    missing = {title, *BASIS, TOTAL} - head
    if missing:
        raise CensusRealTradeError(f"The real trade workbook no longer says {sorted(missing)}")
    column = next(row.index(TOTAL) for row in rows[:first] if TOTAL in row)
    out: dict[date, float] = {}
    year = 0
    for row in rows[first:]:
        if not row or not row[0]:
            continue
        if _YEAR.match(row[0]):
            year = int(row[0])
            continue
        if len(row) <= column or not row[column] or row[0].startswith("Jan."):
            continue  # a note, a month not yet published, or a total such as "Jan.-Dec."
        # The file writes one month "March." (imports, 2015).
        name = row[0].removesuffix("(R)").strip().rstrip(".").lower()
        if name not in _MONTHS:
            raise CensusRealTradeError(f"The real trade workbook has a row {row[0]!r}")
        period = date(year, _MONTHS.index(name) + 1, 1)
        if period in out:
            raise CensusRealTradeError(f"The real trade workbook gives {period} twice")
        try:
            out[period] = float(row[column])
        except ValueError:
            raise CensusRealTradeError(f"{period}: bad value {row[column]!r}") from None
    if not out:
        raise CensusRealTradeError("The real trade workbook has no months")
    return sorted(out.items())


class CensusRealTradeClient(HttpSource):
    source = "census"
    min_interval = 3.0
    error = CensusRealTradeError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 60.0)
        super().__init__(base_url, **kwargs)

    def series(self, book: str, start: date) -> list[tuple[date, float]]:
        if book not in TITLES:
            raise CensusRealTradeError(f"Unknown real trade workbook {book!r}")
        content = self.get(f"{FOLDER}{book}.xlsx", {}, f"{book}.xlsx").content
        return [(p, v) for p, v in parse_workbook(content, TITLES[book]) if p >= start]
