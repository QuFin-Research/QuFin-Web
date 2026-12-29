"""Bank of Mexico, Economic Information System (SIE) API v1 (free key):
https://www.banxico.org.mx/SieAPIRest/service/v1

The limits page (read 29 Dec 2026) allows 200 history requests in five minutes and 10,000 a day;
this client waits two seconds between requests and stops for the run after a 403 or 429 (rule 28).
Terms (same day): anyone may use and reproduce the figures if the bank and its address are named.
The key travels in a header, so it is never in an address, an error or the raw zone.
"""

import re
from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://www.banxico.org.mx/SieAPIRest/service/v1"
KEY_HEADER = "Bmx-Token"
NO_FIGURE = "N/E"  # "it does not exist or is not available"
_CODE = re.compile(r"^S[A-Z]\d+$")


class BanxicoError(SourceError):
    pass


def parse(body: Any, code: str) -> list[tuple[date, float]]:
    """One series, oldest first. Dates are `28/12/2026`; thousands carry a comma."""
    try:
        found = [s for s in body["bmx"]["series"] if s.get("idSerie") == code]
    except (KeyError, TypeError, AttributeError):
        raise BanxicoError(f"The Bank of Mexico sent an unexpected message for {code}") from None
    if len(found) != 1:
        raise BanxicoError(f"The Bank of Mexico returned no series {code}")
    out: dict[date, float] = {}
    for row in found[0].get("datos") or []:
        if row["dato"] == NO_FIGURE:
            continue
        try:
            day, month, year = (int(x) for x in row["fecha"].split("/"))
            period, value = date(year, month, day), float(row["dato"].replace(",", ""))
        except ValueError:
            raise BanxicoError(
                f"Unreadable Bank of Mexico value {row['fecha']}: {row['dato']}"
            ) from None
        if period in out:
            raise BanxicoError(f"{code}: two values for {period}")
        out[period] = value
    if not out:
        raise BanxicoError(f"The Bank of Mexico has no values for {code}")
    return sorted(out.items())


def monthly_from_year_to_date(
    values: list[tuple[date, float]], code: str
) -> list[tuple[date, float]]:
    """Each month's own amount from a running total that starts again every January."""
    totals = dict(values)
    out: list[tuple[date, float]] = []
    for period, total in values:
        if period.month == 1:
            out.append((period, total))
            continue
        before = totals.get(period.replace(month=period.month - 1))
        if before is None:
            raise BanxicoError(f"{code}: the month before {period} is missing from the total")
        out.append((period, round(total - before, 4)))
    return out


class BanxicoClient(HttpSource):
    source = "banxico"
    min_interval = 2.0
    error = BanxicoError

    def __init__(self, api_key: str, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 60.0)
        super().__init__(base_url, headers={KEY_HEADER: api_key}, **kwargs)

    def series(
        self, code: str, start: date, year_to_date: bool = False
    ) -> list[tuple[date, float]]:
        if not _CODE.fullmatch(code):
            raise BanxicoError("Not a valid Bank of Mexico series code")
        body = self.get_json(f"/series/{code}/datos", {"locale": "en"}, code)
        values = parse(body, code)
        if year_to_date:
            values = monthly_from_year_to_date(values, code)
        return [(p, v) for p, v in values if p >= start]
