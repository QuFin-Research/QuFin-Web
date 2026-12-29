"""Statistics Norway, StatBank API v2 (keyless, JSON-stat).

`GET https://data.ssb.no/api/pxwebapi/v2/tables/<table>/data` with one `valueCodes[<dimension>]`
per dimension returns one series (read 29 Dec 2026 for table 08241, volume and price indices of
external trade, quarterly from 1989, 2000 = 100). Terms: CC BY 4.0
(https://www.ssb.no/en/diverse/lisens, read 26 Dec 2026). One request every two seconds.
"""

import re
from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://data.ssb.no"
TIME = "Tid"
_QUARTER = re.compile(r"^(\d{4})K([1-4])$")


class SsbError(SourceError):
    pass


def parse_series(body: Any) -> list[tuple[date, float]]:
    """A JSON-stat table that varies over time only, oldest quarter first."""
    try:
        sizes = dict(zip(body["id"], body["size"], strict=True))
        periods = body["dimension"][TIME]["category"]["index"]
        values = body["value"]
        if any(size != 1 for name, size in sizes.items() if name != TIME):
            raise SsbError("The reply holds more than one series")
        if len(values) != len(periods):
            raise SsbError("The reply has a value missing for a period")
        out = []
        for label, position in periods.items():
            match = _QUARTER.match(label)
            if match is None:
                raise SsbError(f"Unsupported period {label!r}")
            if values[position] is not None:
                period = date(int(match[1]), 3 * int(match[2]) - 2, 1)
                out.append((period, float(values[position])))
    except (KeyError, TypeError, ValueError, IndexError) as exc:
        raise SsbError(f"Not a JSON-stat table ({type(exc).__name__})") from None
    return sorted(out)


class SsbClient(HttpSource):
    source = "ssb"
    min_interval = 2.0
    error = SsbError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 60.0)
        super().__init__(base_url, **kwargs)

    def series(self, table: str, codes: dict[str, str], start: date) -> list[tuple[date, float]]:
        params = {f"valueCodes[{name}]": code for name, code in codes.items()}
        body = self.get_json(
            f"/api/pxwebapi/v2/tables/{table}/data",
            {"lang": "en", "outputFormat": "json-stat2", **params, f"valueCodes[{TIME}]": "*"},
            f"{table}-{'-'.join(codes.values())}",
        )
        return [(p, v) for p, v in parse_series(body) if p >= start]
