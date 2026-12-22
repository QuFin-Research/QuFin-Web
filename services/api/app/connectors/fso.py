"""Swiss Federal Statistical Office (FSO), the SDMX dissemination service, keyless.

Read 22 Dec 2026: https://disseminate.stats.swiss/rest serves each cube as SDMX; asking for the
`application/vnd.sdmx.data+csv` format with a key (one code per dimension) returns the one series.
Terms (opendata.swiss, "terms_by", read 22 Dec 2026): open use for any purpose, the source must
be named ("Source: Federal Statistical Office (FSO), <dataset>"). A missing value carries an
empty cell and the status L ("exists but not disseminated"); it is skipped, never read as zero.
"""

import csv
import io
from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://disseminate.stats.swiss"
CSV = "application/vnd.sdmx.data+csv;version=1.0.0"


class FsoError(SourceError):
    pass


def parse_period(label: str) -> date:
    """`2026-10` is a month and `2026-Q3` a quarter; both are dated by their first day."""
    try:
        year, rest = label.split("-", 1)
        if rest.startswith("Q"):
            return date(int(year), (int(rest[1:]) - 1) * 3 + 1, 1)
        return date(int(year), int(rest), 1)
    except (ValueError, IndexError):
        raise FsoError(f"fso period {label!r} is neither a month nor a quarter") from None


def parse_csv(content: bytes) -> list[tuple[date, float]]:
    """The dated values of one series, oldest first."""
    rows = list(csv.DictReader(io.StringIO(content.decode("utf-8-sig", errors="replace"))))
    out: dict[date, float] = {}
    for row in rows:
        raw = (row.get("OBS_VALUE") or "").strip()
        if not raw:
            continue  # status L or Q: no value, not a zero
        try:
            out[parse_period(row["TIME_PERIOD"])] = float(raw)
        except (KeyError, ValueError):
            raise FsoError(f"fso value {raw!r} is not a number") from None
    if not out:
        raise FsoError("fso returned no values")
    return sorted(out.items())


class FsoClient(HttpSource):
    source = "fso"
    min_interval = 1.0
    error = FsoError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 90.0)
        super().__init__(base_url, **kwargs)

    def series(self, agency_flow: str, key: str, start: date) -> list[tuple[date, float]]:
        """`agency_flow` is `CH1.KEU,DF_KEU_M1`; `key` one code per dimension, dot separated."""
        params = {"startPeriod": start.strftime("%Y-%m")}
        name = f"{agency_flow.split(',')[-1]}-{key}".replace(",", "_")
        res = self.get(
            f"/rest/data/{agency_flow},1.0.0/{key}", params, name, headers={"Accept": CSV}
        )
        return parse_csv(res.content)
