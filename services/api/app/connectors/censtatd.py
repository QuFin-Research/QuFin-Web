"""Hong Kong Census and Statistics Department (C&SD) web table API, keyless.

Read 23 Dec 2026: `https://www.censtatd.gov.hk/api/get.php?id=<table>&lang=en&full_series=1`
returns a whole table as JSON: `dataSet` rows with `freq`, `period` (`2026`, `202611`, or the
quarter's last month `202609`), the statistic `sv` and its unit text `svDesc`, `figure` (empty
when not available: skipped, never read as zero) and `sd_value`, a footnote flag. Rows are
picked by `freq`, `sv`, `svDesc` and any extra column (e.g. `SEX`). The department publishes no
rate limit; one request a second, a plain User-Agent.
"""

from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://www.censtatd.gov.hk"


class CensTatdError(SourceError):
    pass


def parse_period(label: str, freq: str) -> date:
    """A year `2026`, a month `202611`, or a quarter given by its last month `202609`: dated by
    the first day of the month, or of the quarter."""
    try:
        if len(label) == 4:
            return date(int(label), 1, 1)
        year, month = int(label[:4]), int(label[4:6])
    except ValueError:
        raise CensTatdError(f"censtatd period {label!r} is not a year or month") from None
    if freq == "Q":
        month -= 2
    if not 1 <= month <= 12:
        raise CensTatdError(f"censtatd period {label!r} is not valid for frequency {freq}")
    return date(year, month, 1)


def parse_table(
    body: Any, freq: str, sv: str, sv_desc: str, extra: dict[str, str]
) -> list[tuple[date, float]]:
    status = (body.get("header") or {}).get("status") or {}
    if status.get("name") != "Success" or "dataSet" not in body:
        raise CensTatdError("censtatd table request was not successful")
    out: dict[date, float] = {}
    for row in body["dataSet"]:
        if row.get("freq") != freq or row.get("sv") != sv or row.get("svDesc") != sv_desc:
            continue
        if any(str(row.get(k)) != v for k, v in extra.items()):  # some codes are numbers
            continue
        figure = row.get("figure")
        if figure is None or figure == "":
            continue
        try:
            out[parse_period(str(row["period"]), freq)] = float(figure)
        except (TypeError, ValueError):
            raise CensTatdError(f"censtatd figure {figure!r} is not a number") from None
    if not out:
        raise CensTatdError(f"censtatd returned no values for {sv} ({sv_desc})")
    return sorted(out.items())


class CensTatdClient(HttpSource):
    source = "censtatd"
    min_interval = 1.0
    error = CensTatdError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 90.0)
        super().__init__(base_url, **kwargs)

    def series(
        self,
        table: str,
        freq: str,
        sv: str,
        sv_desc: str,
        extra: dict[str, str],
        start: date,
    ) -> list[tuple[date, float]]:
        body = self.get_json(
            "/api/get.php", {"id": table, "lang": "en", "full_series": 1}, f"table-{table}"
        )
        return [(d, v) for d, v in parse_table(body, freq, sv, sv_desc, extra) if d >= start]
