"""Singapore Department of Statistics, Table Builder API (keyless).

`GET https://tablebuilder.singstat.gov.sg/api/table/tabledata/<table id>` returns
`{"Data": {"row": [{"seriesNo", "rowText", "uoM", "columns": [{"key": "2026 3Q", "value": "2"}]}]}}`
(verified 13 Nov 2026 for table M182342, "Unemployment Rate (End Of Period), Quarterly,
Seasonally Adjusted", whose row 1 is "Total Unemployment Rate, (SA)", 1992 1Q to 2026 3Q). The
search endpoint `/api/table/resourceid?keyword=...` found the table. Terms: Singapore Open Data
Licence v1.0, read 24 Dec 2026 (docs/licence-register.md).

A reply holds at most 5,000 values and is cut off there without saying so: asked for whole, table
M451002 ends its exports of oil in March 2012 (seen 24 Dec 2026). So one row is asked for at a time
(`seriesNoORrowNo`), and a reply that reaches the limit is an error, never a shorter series.

This client asks for one table every two seconds, names itself and stops for the run after a 403
or 429 (rule 28).
"""

import re
from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://tablebuilder.singstat.gov.sg"
_TABLE = re.compile(r"^[A-Z][0-9]{4,8}$")
_QUARTER = re.compile(r"^(\d{4}) ([1-4])Q$")
_MONTH = re.compile(r"^(\d{4}) ([A-Z][a-z]{2})$")
_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
REPLY_LIMIT = 5000  # values in one reply
_EMPTY = frozenset({"", "na", "NA", "-"})


class SingStatError(SourceError):
    pass


def parse_quarter(key: str) -> date:
    """Read "2026 3Q" as 2026-07-01."""
    match = _QUARTER.match(key.strip())
    if not match:
        raise SingStatError(f"Unsupported SingStat period {key!r}")
    return date(int(match[1]), 3 * int(match[2]) - 2, 1)


def parse_period(key: str) -> date:
    """Read "2026 3Q" as 2026-07-01 and "2026 Nov" as 2026-11-01."""
    match = _MONTH.match(key.strip())
    if match and match[2] in _MONTHS:
        return date(int(match[1]), _MONTHS.index(match[2]) + 1, 1)
    return parse_quarter(key)


class SingStatClient(HttpSource):
    source = "singstat"
    min_interval = 2.0  # rule 28: no stated rate; one table every two seconds
    error = SingStatError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 60.0)
        super().__init__(base_url, **kwargs)

    def series(
        self, table_id: str, series_no: str, start: date | None = None
    ) -> list[tuple[date, float]]:
        """One row of a monthly or quarterly table as observations from `start`, oldest first."""
        if not _TABLE.fullmatch(table_id):
            raise SingStatError("Not a valid SingStat table id")
        body = self.get_json(
            f"/api/table/tabledata/{table_id}", {"seriesNoORrowNo": series_no}, table_id
        )
        rows = (body.get("Data") or {}).get("row") or []
        if sum(len(r.get("columns", [])) for r in rows) >= REPLY_LIMIT:
            raise SingStatError(f"Table {table_id}: the reply reached its limit and may be cut off")
        row = next((r for r in rows if str(r.get("seriesNo")) == series_no), None)
        if row is None:
            raise SingStatError(f"Table {table_id} has no series {series_no}")
        observations = []
        for column in row.get("columns", []):
            raw = str(column.get("value", "")).strip()
            if raw in _EMPTY:
                continue
            period = parse_period(str(column.get("key", "")))
            if start is not None and period < start:
                continue
            try:
                observations.append((period, float(raw)))
            except ValueError:
                raise SingStatError(f"Table {table_id}: bad value {raw!r}") from None
        if not observations:
            raise SingStatError(f"Table {table_id} series {series_no} has no observations")
        return sorted(observations)
