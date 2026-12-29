"""Statistics Sweden (SCB) statistical database, PxWebApi 2, keyless.

Read 29 Dec 2026: `https://api.scb.se/OV0104/v2beta/api/v2/tables/<table>/data` with one
`valueCodes[<variable>]` for each variable returns JSON-stat 2: the periods in `Tid` ("2026M10",
"2026K3") and one value for each, null when not available (skipped, never zero). Licence: CC0.
The documented limit is 30 calls in 10 seconds; one request a second is made.
"""

import re
from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://api.scb.se"
_ROOT = "/OV0104/v2beta/api/v2/tables/"
_PERIOD = re.compile(r"^(\d{4})([MK])(\d{1,2})$")


class ScbError(SourceError):
    pass


def parse_period(code: str) -> date:
    found = _PERIOD.match(code)
    if found is None:
        raise ScbError(f"Statistics Sweden period {code!r} is not a month or quarter")
    number = int(found[3])
    try:
        return date(int(found[1]), number if found[2] == "M" else number * 3 - 2, 1)
    except ValueError as exc:
        raise ScbError(f"Statistics Sweden period {code!r} does not exist") from exc


def parse_series(body: Any) -> list[tuple[date, float]]:
    """The periods of a reply that holds one series, oldest first."""
    try:
        index = body["dimension"]["Tid"]["category"]["index"]
        values, size = body["value"], body["size"]
    except (KeyError, TypeError) as exc:
        raise ScbError("Statistics Sweden did not return a table") from exc
    codes = sorted(index, key=lambda code: index[code]) if isinstance(index, dict) else list(index)
    if max(size) != len(codes) or sorted(size)[:-1] != [1] * (len(size) - 1):
        raise ScbError(f"Statistics Sweden returned more than one series: sizes {size}")
    if len(values) != len(codes):
        raise ScbError("Statistics Sweden returned another number of values than periods")
    found = [
        (parse_period(code), float(value))
        for code, value in zip(codes, values, strict=True)
        if value is not None
    ]
    if not found:
        raise ScbError("Statistics Sweden returned no values")
    return sorted(found)


class ScbClient(HttpSource):
    source = "scb"
    min_interval = 1.0  # rule 28: 30 calls in 10 seconds are allowed
    error = ScbError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 60.0)
        super().__init__(base_url, **kwargs)

    def series(
        self, table: str, select: tuple[tuple[str, str], ...], start: date
    ) -> list[tuple[date, float]]:
        params = {f"valueCodes[{name}]": code for name, code in (*select, ("Tid", "*"))}
        params |= {"lang": "en", "outputFormat": "json-stat2"}
        body = self.get_json(f"{_ROOT}{table}/data", params, table)
        return [(p, v) for p, v in parse_series(body) if p >= start]
