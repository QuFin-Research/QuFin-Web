"""Malaysia's open data portal (data.gov.my), keyless: the Department of Statistics' tables.

Read 29 Dec 2026: `https://api.data.gov.my/data-catalogue/?id=<table>` returns a list of records,
one a month, each with a `date` (`2026-10-01`) and one field per statistic, null when not
available (skipped, never zero). Licence: CC BY 4.0 (the table pages and developer.data.gov.my).
The documented limit is 4 requests a minute, so requests are 16 seconds apart and a table is
asked for once in a run.
"""

from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://api.data.gov.my"
PATH = "/data-catalogue/"


class DataGovMyError(SourceError):
    pass


def parse_records(
    body: Any, field: str, where: tuple[tuple[str, str], ...]
) -> list[tuple[date, float]]:
    """The months of the rows that match `where`, oldest first."""
    if not isinstance(body, list):
        raise DataGovMyError("data.gov.my did not return a list of records")
    out: dict[date, float] = {}
    for rec in body:
        if any(rec.get(name) != value for name, value in where) or rec.get(field) is None:
            continue
        try:
            month, value = date.fromisoformat(str(rec.get("date"))), float(rec[field])
        except ValueError as exc:
            raise DataGovMyError(f"data.gov.my record {rec} is not a month and number") from exc
        if month in out:
            raise DataGovMyError(f"data.gov.my has two values of {field} for {month}")
        out[month] = value
    if not out:
        raise DataGovMyError(f"data.gov.my returned no values for {field}")
    return sorted(out.items())


class DataGovMyClient(HttpSource):
    source = "datagovmy"
    min_interval = 16.0  # rule 28: 4 requests a minute are allowed
    error = DataGovMyError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 60.0)
        super().__init__(base_url, **kwargs)
        self._tables: dict[str, Any] = {}

    def series(
        self, table: str, field: str, where: tuple[tuple[str, str], ...], start: date
    ) -> list[tuple[date, float]]:
        if table not in self._tables:
            self._tables[table] = self.get_json(PATH, {"id": table}, table)
        return [(p, v) for p, v in parse_records(self._tables[table], field, where) if p >= start]
