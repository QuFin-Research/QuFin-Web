"""Department of Statistics Malaysia, external trade indices (keyless CSV).

`https://storage.dosm.gov.my/trade/tradeidx.csv` (read 29 Dec 2026) has the columns date, section,
exports_unit_value, exports_volume, imports_unit_value, imports_volume, terms_of_trade: one row a
month and section from January 2015, 2010 = 100. The page does not say whether it is adjusted.
Licence: CC BY 4.0 (https://open.dosm.gov.my/data-catalogue/tradeidx). The department's API allows
4 requests a minute, so this client waits 15 seconds between requests and reads the file once a
run (rule 28). The file storage has no robots.txt (404).
"""

import csv
import io
from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://storage.dosm.gov.my"
PATH = "/trade/tradeidx.csv"


class DosmError(SourceError):
    pass


def parse_table(text: str, section: str, column: str) -> list[tuple[date, float]]:
    reader = csv.DictReader(io.StringIO(text))
    if not {"date", "section", column} <= set(reader.fieldnames or ()):
        raise DosmError(f"The trade index file has no column {column!r}")
    out: dict[date, float] = {}
    for row in reader:
        if row["section"] != section or not row[column]:
            continue
        try:
            period, value = date.fromisoformat(row["date"]), float(row[column])
        except ValueError:
            raise DosmError(f"The trade index file has a bad row for {row['date']!r}") from None
        if period in out:
            raise DosmError(f"The trade index file gives {period} twice")
        out[period] = value
    if not out:
        raise DosmError(f"The trade index file has no values for {section!r}")
    return sorted(out.items())


class DosmClient(HttpSource):
    source = "dosm"
    min_interval = 15.0
    error = DosmError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 60.0)
        super().__init__(base_url, **kwargs)
        self._text: str | None = None

    def series(self, column: str, start: date) -> list[tuple[date, float]]:
        if self._text is None:
            self._text = self.get(PATH, {}, "tradeidx.csv").content.decode("utf-8-sig")
        return [(p, v) for p, v in parse_table(self._text, "overall", column) if p >= start]
