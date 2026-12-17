"""Bank of Canada Valet API, keyless.

Terms read 17 Dec 2026 (www.bankofcanada.ca/terms): content may be used, copied and distributed
freely with attribution to the Bank, with due diligence on accuracy, and a notice to buyers when
it goes into a paid service or document that it came from the Bank's free website. The Valet
terms ask clients not to circumvent request limits. robots.txt blocks only admin paths.
"""

from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://www.bankofcanada.ca"


class BocError(SourceError):
    pass


def parse_observations(body: Any, series: str) -> list[tuple[date, float]]:
    """Daily values of one series, oldest first; blank days are skipped."""
    rows = body.get("observations") if isinstance(body, dict) else None
    if not isinstance(rows, list):
        raise BocError("boc response has no observations")
    out: dict[date, float] = {}
    for row in rows:
        cell = (row.get(series) or {}).get("v")
        if cell in (None, ""):
            continue
        try:
            out[date.fromisoformat(str(row["d"]))] = float(cell)
        except (KeyError, ValueError):
            raise BocError(f"boc observation {row!r} is not a dated number") from None
    if not out:
        raise BocError("boc returned no values")
    return sorted(out.items())


class BocClient(HttpSource):
    source = "boc"
    min_interval = 2.0
    error = BocError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 90.0)
        super().__init__(base_url, **kwargs)

    def series(self, series: str, start: date) -> list[tuple[date, float]]:
        body = self.get_json(
            f"/valet/observations/{series}/json",
            {"start_date": start.isoformat()},
            f"valet-{series}",
        )
        return parse_observations(body, series)
