"""Statistics Canada: the Web Data Service (WDS), keyless.

Licence read 17 Dec 2026 (www.statcan.gc.ca/en/terms-conditions/open-licence): the Statistics
Canada Open Licence allows use, publication and sale in value-added products with the notice
"Source: Statistics Canada, name of product, reference date. Reproduced and distributed on an 'as
is' basis with the permission of Statistics Canada." A series is read by its vector id over a
period range; every point carries its scale (`scalarFactorCode`: 0 units, 3 thousands, 6
millions), which is checked against the declared one so a rescaled table is an error.
"""

from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://www150.statcan.gc.ca"
RANGE_PATH = "/t1/wds/rest/getDataFromVectorByReferencePeriodRange"
SCALES = {0: "units", 3: "thousands", 6: "millions"}


class StatcanError(SourceError):
    pass


def parse_points(body: Any, scalar: int) -> list[tuple[date, float]]:
    """The dated values of a range answer for one vector, oldest first."""
    first = body[0] if isinstance(body, list) and body else None
    if not isinstance(first, dict) or first.get("status") != "SUCCESS":
        raise StatcanError("statcan response is not a successful vector answer")
    points = (first.get("object") or {}).get("vectorDataPoint")
    if not isinstance(points, list):
        raise StatcanError("statcan response has no data points")
    out: dict[date, float] = {}
    for p in points:
        if p.get("value") is None:
            continue  # a suppressed or not-yet-available cell
        found = p.get("scalarFactorCode")
        if found != scalar:
            raise StatcanError(
                f"statcan scale is {SCALES.get(found, found)} for {p.get('refPer')}, "
                f"declared {SCALES.get(scalar, scalar)}"
            )
        try:
            out[date.fromisoformat(str(p["refPer"]))] = float(p["value"])
        except (KeyError, ValueError):
            raise StatcanError(f"statcan point {p!r} is not a dated number") from None
    if not out:
        raise StatcanError("statcan returned no values")
    return sorted(out.items())


class StatcanClient(HttpSource):
    source = "statcan"
    min_interval = 1.0
    error = StatcanError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 90.0)
        super().__init__(base_url, **kwargs)

    def vector(self, vector_id: int, scalar: int, start: date) -> list[tuple[date, float]]:
        params = {
            "vectorIds": f'"{vector_id}"',
            "startRefPeriod": start.isoformat(),
            "endReferencePeriod": "2099-12-31",
        }
        body = self.get_json(RANGE_PATH, params, f"vector-{vector_id}")
        return parse_points(body, scalar)
