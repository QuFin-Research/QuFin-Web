"""World Bank commodity prices: the monthly workbook of the "Pink Sheet".

The workbook's address changes every year, so it is read from the publisher's page each time. The
page and the file are two requests a month. The sheet "Monthly Prices" has a row of names, a row
of units, then one row per month ("2026M11") with ".." where a price is not available.
"""

import io
import re
from datetime import date
from typing import Any

import httpx

from app.connectors.base import HttpSource, SourceError
from app.connectors.xlsx_lite import XlsxError, read_rows

PAGE = "/en/research/commodity-markets"
SHEET = "Monthly Prices"
_FILE = re.compile(
    r"https://thedocs\.worldbank\.org/[A-Za-z0-9/_.-]+/CMO-Historical-Data-Monthly\.xlsx"
)
_MONTH = re.compile(r"^(\d{4})M(\d{2})$")

type Column = tuple[str, list[tuple[date, float]]]  # the unit, then the months oldest first


class PinkSheetError(SourceError):
    pass


def parse_workbook(data: bytes) -> dict[str, Column]:
    """{heading: (unit, months)} for every price in the workbook."""
    try:
        rows = list(read_rows(io.BytesIO(data), SHEET))
    except (XlsxError, KeyError) as exc:
        raise PinkSheetError(f"The price workbook could not be read: {exc}") from exc
    first = next((i for i, r in enumerate(rows) if r and r[0] and _MONTH.match(r[0])), None)
    if first is None or first < 2:
        raise PinkSheetError("The price workbook has no monthly rows")
    names, units = rows[first - 2], rows[first - 1]
    found: dict[str, Column] = {}
    for column, name in enumerate(names):
        if not name:
            continue
        # Two stars mark a note under the table; they are not part of the name.
        heading = name.replace("*", "").strip()
        if heading in found:
            raise PinkSheetError(f"The price workbook has two columns named {heading!r}")
        unit = (units[column] if column < len(units) else None) or ""
        months: list[tuple[date, float]] = []
        for row in rows[first:]:
            stamp = _MONTH.match(row[0]) if row and row[0] else None
            text = row[column] if column < len(row) else None
            if stamp is None or text is None:
                continue
            try:
                value = float(text)
            except ValueError:  # ".." or another mark for "not available"
                continue
            months.append((date(int(stamp[1]), int(stamp[2]), 1), value))
        found[heading] = (unit.strip().strip("()"), months)
    return found


class PinkSheetClient(HttpSource):
    source = "worldbank"
    min_interval = 3.0  # rule 28: no stated limit; the same pace as the World Bank's data service
    error = PinkSheetError

    def __init__(self, base_url: str = "https://www.worldbank.org", **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 120.0)
        super().__init__(base_url, **kwargs)
        self._prices: dict[str, Column] | None = None

    def describe_error(self, res: httpx.Response) -> str:
        return res.reason_phrase

    def prices(self) -> dict[str, Column]:
        """Every monthly price; the file is read once per client."""
        if self._prices is None:
            page = self.get(PAGE, {}, "pink-sheet-page").text
            link = _FILE.search(page)
            if link is None:
                raise PinkSheetError("The commodity page has no link to the monthly workbook")
            self._prices = parse_workbook(self.get(link[0], {}, "pink-sheet-monthly").content)
        return self._prices
