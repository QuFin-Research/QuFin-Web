"""Australian Bureau of Statistics: the SDMX data API (data.api.abs.gov.au), keyless.

Licence read 18 Dec 2026 (www.abs.gov.au/website-privacy-copyright-and-disclaimer): all material
on the ABS website is under Creative Commons Attribution 4.0 International (the API serves the
same statistics), so use in a paid product needs attribution to the ABS and a link to the licence.
One series is read by flow and key; each series carries its unit multiplier (`UNIT_MULT`: 0 units,
3 thousands, 6 millions), which is checked against the declared one so a rescaled table is an
error.
"""

import re
from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://data.api.abs.gov.au"
ACCEPT = {"Accept": "application/vnd.sdmx.data+json"}
SCALES = {0: "units", 3: "thousands", 6: "millions"}
_PERIOD = re.compile(r"^(\d{4})(?:-(?:(\d{2})|Q([1-4])))?$")


class AbsApiError(SourceError):
    pass


def parse_period(label: str) -> date:
    """First day of the month, quarter or year a period label names."""
    m = _PERIOD.match(label)
    if not m:
        raise AbsApiError(f"abs period {label!r} is not a month, quarter or year")
    year, month, quarter = int(m.group(1)), m.group(2), m.group(3)
    if month:
        return date(year, int(month), 1)
    if quarter:
        return date(year, 3 * int(quarter) - 2, 1)
    return date(year, 1, 1)


def parse_series(body: Any, scale: int) -> list[tuple[date, float]]:
    """The dated values of a one-series answer, oldest first."""
    try:
        data = body["data"]
        structure = data["structures"][0]
        series = list(data["dataSets"][0]["series"].values())
        periods = structure["dimensions"]["observation"][0]["values"]
    except (KeyError, IndexError, TypeError):
        raise AbsApiError("abs response is not an SDMX-JSON data answer") from None
    if len(series) != 1:
        raise AbsApiError(f"abs key matched {len(series)} series, expected exactly one")
    only = series[0]
    attributes = structure.get("attributes", {}).get("series", [])
    for position, attribute in enumerate(attributes):
        if attribute.get("id") == "UNIT_MULT":
            code = only["attributes"][position]
            found = int(attribute["values"][code]["id"])
            if found != scale:
                raise AbsApiError(
                    f"abs scale is {SCALES.get(found, found)}, declared {SCALES.get(scale, scale)}"
                )
    out: dict[date, float] = {}
    for index, cell in only["observations"].items():
        value = cell[0] if cell else None
        if value is None:
            continue
        out[parse_period(periods[int(index)]["id"])] = float(value)
    if not out:
        raise AbsApiError("abs returned no values")
    return sorted(out.items())


class AbsApiClient(HttpSource):
    source = "abs"
    min_interval = 2.0
    error = AbsApiError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 120.0)
        super().__init__(base_url, **kwargs)

    def series(self, flow: str, key: str, scale: int, start: date) -> list[tuple[date, float]]:
        res = self.get(
            f"/rest/data/{flow}/{key}",
            {"startPeriod": str(start.year), "detail": "full"},
            f"{flow}-{key}",
            headers=ACCEPT,
        )
        try:
            body = res.json()
        except ValueError:
            raise AbsApiError("abs returned a response that is not JSON") from None
        return parse_series(body, scale)
