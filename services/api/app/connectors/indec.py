"""Argentina's open data time series service, which carries INDEC's national accounts:
https://apis.datos.gob.ar/series (no key; the host has no robots.txt, read 30 Dec 2026).

Terms: the dataset is marked Creative Commons Attribution 4.0. No request limit was found; this
client waits two seconds between requests and stops for the run after a refusal (rule 28).
"""

import re
from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://apis.datos.gob.ar/series/api"
_CODE = re.compile(r"^[\w.]+$")
_QUARTERLY = "quarter"
_MAX_ROWS = 1000


class IndecError(SourceError):
    pass


def parse(body: Any, code: str) -> list[tuple[date, float]]:
    """One quarterly series, oldest first."""
    try:
        rows, (span, about) = body["data"], body["meta"]
        found, frequency = about["field"]["id"], span["frequency"]
    except (KeyError, TypeError, ValueError):
        raise IndecError(f"INDEC sent an unexpected message for {code}") from None
    if found != code or frequency != _QUARTERLY:
        raise IndecError(f"INDEC answered {found} ({frequency}) when asked for {code}")
    out: dict[date, float] = {}
    for stamp, value in rows:
        if value is None:
            continue
        try:
            period, number = date.fromisoformat(stamp), float(value)
        except (TypeError, ValueError):
            raise IndecError(f"INDEC {code}: unreadable row {stamp}") from None
        if period in out:
            raise IndecError(f"INDEC {code}: two values for {period}")
        out[period] = number
    if not out:
        raise IndecError(f"INDEC has no values for {code}")
    return sorted(out.items())


class IndecClient(HttpSource):
    source = "indec"
    min_interval = 2.0
    error = IndecError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 60.0)
        super().__init__(base_url, **kwargs)

    def series(self, code: str, start: date) -> list[tuple[date, float]]:
        if not _CODE.match(code):
            raise IndecError("Not a valid series id")
        params = {"ids": code, "format": "json", "limit": _MAX_ROWS, "metadata": "full"}
        body = self.get_json("/series/", params, code)
        return [(p, v) for p, v in parse(body, code) if p >= start]
