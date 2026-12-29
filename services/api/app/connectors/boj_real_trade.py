"""Bank of Japan, real exports and real imports (keyless workbook).

`https://www.boj.or.jp/en/research/research_data/reri/rs_reri.xlsx` (read 29 Dec 2026): sheet
`Data1` has one row a month from January 1975, an Excel date, real exports and real imports, both
seasonally adjusted, 2020 = 100. The Bank divides the customs values by its own price indices. The
headings are checked at each read. The file is read once a run (rule 28).
"""

from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError
from app.connectors.spreadsheet import TableError, open_table, serial_to_date

BASE_URL = "https://www.boj.or.jp"
PATH = "/en/research/research_data/reri/rs_reri.xlsx"
SHEET = "Data1"
ADJUSTMENT = "s.a., CY 2020=100"


class BojRealTradeError(SourceError):
    pass


def parse_workbook(data: bytes) -> dict[str, list[tuple[date, float]]]:
    """{heading: months, oldest first} for the two columns of the sheet."""
    try:
        rows = list(open_table(data).rows(SHEET))
        head = next((i for i, r in enumerate(rows) if r and r[0] == "Monthly"), None)
        if head is None or head + 1 >= len(rows):
            raise BojRealTradeError("The real trade workbook has no heading row")
        names, bases = rows[head], rows[head + 1]
        found: dict[str, list[tuple[date, float]]] = {}
        for column, name in enumerate(names[1:], start=1):
            if not name:
                continue
            base = (bases[column] if column < len(bases) else None) or ""
            if not base.startswith(ADJUSTMENT):
                raise BojRealTradeError(f"{name}: the basis is now {base!r}")
            months: list[tuple[date, float]] = []
            for row in rows[head + 2 :]:
                if len(row) > column and row[0] and row[column]:
                    months.append((serial_to_date(row[0]).replace(day=1), float(row[column] or "")))
            found[name] = sorted(months)
    except (TableError, ValueError, KeyError) as exc:
        raise BojRealTradeError(f"The real trade workbook could not be read: {exc}") from None
    return found


class BojRealTradeClient(HttpSource):
    source = "boj"
    min_interval = 2.0  # rule 28: no published limit found
    error = BojRealTradeError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 60.0)
        super().__init__(base_url, **kwargs)
        self._columns: dict[str, list[tuple[date, float]]] | None = None

    def series(self, column: str, start: date) -> list[tuple[date, float]]:
        if self._columns is None:
            self._columns = parse_workbook(self.get(PATH, {}, "rs_reri.xlsx").content)
        if not self._columns.get(column):
            raise BojRealTradeError(f"The real trade workbook has no column {column!r}")
        return [(p, v) for p, v in self._columns[column] if p >= start]
