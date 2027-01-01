"""Central Bank of Nigeria: the data behind its inflation table (www.cbn.gov.ng/rates).

robots.txt allows it; the Bank states no limit (read 1 Jan 2027). One request holds every month.
"""

from datetime import date
from typing import Any

import httpx

from app.connectors.base import HttpSource, SourceError


class CbnError(SourceError):
    pass


def parse_inflation(rows: Any) -> list[tuple[date, float]]:
    """The headline 12-month rate of every month, oldest first."""
    if not isinstance(rows, list) or not rows:
        raise CbnError("The inflation table is empty or not a list")
    found: dict[date, float] = {}
    for row in rows:
        try:
            period = date(int(row["tyear"]), int(row["tmonth"]), 1)
            text = row["allItemsYearOn"]
            if text in (None, ""):
                continue
            value = float(text)
        except (KeyError, TypeError, ValueError) as exc:
            raise CbnError(f"A row of the inflation table could not be read: {exc}") from exc
        if found.setdefault(period, value) != value:
            raise CbnError(f"{period} appears twice with different figures")
    return sorted(found.items())


class CbnClient(HttpSource):
    source = "cbn"
    min_interval = 2.0  # rule 28: no stated limit
    error = CbnError

    def __init__(self, base_url: str = "https://www.cbn.gov.ng", **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 60.0)
        super().__init__(base_url, **kwargs)

    def describe_error(self, res: httpx.Response) -> str:
        return res.reason_phrase

    def headline_inflation(self) -> list[tuple[date, float]]:
        res = self.get("/api/GetAllInflationRates", {}, "inflation")
        try:
            return parse_inflation(res.json())
        except ValueError as exc:
            raise CbnError("cbn returned a response that is not JSON") from exc
