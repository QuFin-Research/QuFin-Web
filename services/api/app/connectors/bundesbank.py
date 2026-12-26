"""Deutsche Bundesbank time series (SDMX web service, CSV, keyless).

`GET /rest/data/<flow>/<key>?format=csv&lang=en` returns the whole series: header rows, then
`2026-12-23,3.07,` for each day. A day without a price is `.` with a comment and is skipped, never
read as zero (read 26 Dec 2026). Terms, read the same day (bundesbank.de, "Terms of use regarding
the reuse of ESCB statistics"): free reuse, commercial included, with the source quoted and the
statistics not modified. No request limit is stated: two seconds apart (rule 28).
"""

import csv
import io
import re
from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://api.statistiken.bundesbank.de"
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class BundesbankError(SourceError):
    pass


def parse_csv(text: str, key: str) -> list[tuple[date, float]]:
    rows = list(csv.reader(io.StringIO(text.lstrip("\ufeff"))))
    if not rows or len(rows[0]) < 2 or rows[0][1] != key.replace("/", "."):
        raise BundesbankError("The Bundesbank returned another table than the one asked for")
    out: list[tuple[date, float]] = []
    for row in rows[1:]:
        if len(row) < 2 or not _DAY.match(row[0]) or row[1].strip() in ("", "."):
            continue
        try:
            out.append((date.fromisoformat(row[0]), float(row[1])))
        except ValueError:
            raise BundesbankError("Unreadable Bundesbank row") from None
    if not out:
        raise BundesbankError("The Bundesbank returned no values")
    return sorted(out)


class BundesbankClient(HttpSource):
    source = "bundesbank"
    min_interval = 2.0
    error = BundesbankError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 60.0)
        super().__init__(base_url, **kwargs)

    def series(self, code: str, start: date, today: date) -> list[tuple[date, float]]:
        label = code.rsplit("/", 1)[-1]
        text = self.get(f"/rest/data/{code}", {"format": "csv", "lang": "en"}, label).text
        return [(d, v) for d, v in parse_csv(text, code) if start <= d <= today]
