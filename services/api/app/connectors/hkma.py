"""Hong Kong Monetary Authority (HKMA) open API, keyless.

Read 23 Dec 2026: `https://api.hkma.gov.hk/public/market-data-and-statistics/<path>` returns
`{"header": {"success": ...}, "result": {"records": [...]}}`; a record holds `end_of_month`
(`2026-11`) and one field per statistic, null when not available (skipped, never zero). Terms
(apidocs.hkma.gov.hk, read 23 Dec 2026): free, no registration; commercial use of the API
allowed with the HKMA named as source; no rate limit stated: one request a second.
"""

from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://api.hkma.gov.hk"
_ROOT = "/public/market-data-and-statistics/"
PAGE_SIZE = 1000


class HkmaError(SourceError):
    pass


def parse_records(body: Any, field: str) -> list[tuple[date, float]]:
    header = body.get("header") or {}
    if header.get("success") is not True:
        raise HkmaError(f"hkma request was not successful: {header.get('err_msg', 'unknown')}")
    out: dict[date, float] = {}
    for rec in (body.get("result") or {}).get("records", []):
        value, label = rec.get(field), rec.get("end_of_month")
        if value is None or not label:
            continue
        try:
            year, month = str(label).split("-")
            out[date(int(year), int(month), 1)] = float(value)
        except ValueError:
            raise HkmaError(f"hkma record {label!r}={value!r} is not a month and number") from None
    if not out:
        raise HkmaError(f"hkma returned no values for {field}")
    return sorted(out.items())


class HkmaClient(HttpSource):
    source = "hkma"
    min_interval = 1.0
    error = HkmaError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        super().__init__(base_url, **kwargs)

    def series(self, path: str, field: str, start: date) -> list[tuple[date, float]]:
        body = self.get_json(
            _ROOT + path,
            {"pagesize": PAGE_SIZE, "offset": 0, "sortby": "end_of_month", "sortorder": "asc"},
            f"{path.replace('/', '-')}",
        )
        return [(d, v) for d, v in parse_records(body, field) if d >= start]
