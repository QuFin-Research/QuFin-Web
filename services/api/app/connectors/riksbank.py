"""Sveriges Riksbank interest and exchange rates (SWEA API, JSON, keyless).

`GET /swea/v1/Observations/<series>/<from>/<to>` returns `[{"date": "2026-12-23", "value": 2.678}]`,
one row per banking day (read 26 Dec 2026). Terms, read the same day (riksbank.se, "Open data"):
free further use with the source and date named and no claim of partnership. The API limits calls
per address and does not state the number on that page, so calls are twelve seconds apart (rule 28).
"""

from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://api.riksbank.se"


class RiksbankError(SourceError):
    pass


def parse_observations(rows: Any) -> list[tuple[date, float]]:
    if not isinstance(rows, list) or not rows:
        raise RiksbankError("The Riksbank returned no observations")
    out: dict[date, float] = {}
    for row in rows:
        try:
            if row["value"] is None:
                continue
            out[date.fromisoformat(row["date"])] = float(row["value"])
        except (KeyError, TypeError, ValueError):
            raise RiksbankError("Unreadable Riksbank observation") from None
    if not out:
        raise RiksbankError("The Riksbank returned no values")
    return sorted(out.items())


class RiksbankClient(HttpSource):
    source = "riksbank"
    min_interval = 12.0
    error = RiksbankError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 60.0)
        super().__init__(base_url, **kwargs)

    def series(self, code: str, start: date, today: date) -> list[tuple[date, float]]:
        path = f"/swea/v1/Observations/{code}/{start.isoformat()}/{today.isoformat()}"
        try:
            rows = self.get(path, {}, code).json()
        except ValueError:
            raise RiksbankError("The Riksbank answer is not JSON") from None
        return [(d, v) for d, v in parse_observations(rows) if d >= start]
