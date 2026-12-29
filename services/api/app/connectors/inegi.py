"""INEGI, Mexico's statistics office: indicators API v2.0 (free key):
https://www.inegi.org.mx/servicios/api_indicadores.html

Terms (read 29 Dec 2026): free use, commercial included, if INEGI and the product are named. No
request limit was found; this client waits two seconds between requests and stops for the run
after a 403 or 429 (rule 28).

The key is part of the address, so this client keeps the address out of its errors, and the raw
zone stores only the answer. httpx writes addresses to its own log at INFO: it is raised to
WARNING here.
"""

import logging
import re
from datetime import date
from typing import Any

import httpx

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://www.inegi.org.mx/app/api/indicadores/desarrolladores/jsonxml"
_PERIOD = re.compile(r"^(\d{4})/(\d{2})$")
NATIONAL, MONTHLY = "0", "8"


class InegiError(SourceError):
    pass


def parse(body: Any, code: str) -> list[tuple[date, float]]:
    """One monthly national series, oldest first."""
    try:
        [found] = [s for s in body["Series"] if s["INDICADOR"] == code]
        rows, frequency = found["OBSERVATIONS"], found["FREQ"]
    except (KeyError, TypeError, ValueError):
        raise InegiError(f"INEGI sent an unexpected message for {code}") from None
    if frequency != MONTHLY:
        raise InegiError(f"INEGI {code} is not monthly (frequency {frequency})")
    out: dict[date, float] = {}
    for row in rows:
        if row["OBS_VALUE"] in (None, ""):
            continue
        month = _PERIOD.match(row["TIME_PERIOD"])
        if month is None or row["COBER_GEO"] != NATIONAL:
            raise InegiError(f"INEGI {code}: unexpected row {row['TIME_PERIOD']}")
        period = date(int(month[1]), int(month[2]), 1)
        if period in out:
            raise InegiError(f"INEGI {code}: two values for {period}")
        try:
            out[period] = float(row["OBS_VALUE"])
        except ValueError:
            raise InegiError(f"INEGI {code}: unreadable value for {period}") from None
    if not out:
        raise InegiError(f"INEGI has no values for {code}")
    return sorted(out.items())


class InegiClient(HttpSource):
    source = "inegi"
    min_interval = 2.0
    error = InegiError

    def __init__(self, api_key: str, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 60.0)
        logging.getLogger("httpx").setLevel(logging.WARNING)
        self._key = api_key
        super().__init__(base_url, **kwargs)

    def describe_error(self, res: httpx.Response) -> str:
        return super().describe_error(res).replace(self._key, "***")

    def series(self, code: str, start: date) -> list[tuple[date, float]]:
        if not code.isdigit():
            raise InegiError("Not a valid INEGI indicator number")
        path = f"/INDICATOR/{code}/en/00/false/BIE-BISE/2.0/{self._key}"
        body = self.get_json(path, {"type": "json"}, code)
        return [(p, v) for p, v in parse(body, code) if p >= start]
