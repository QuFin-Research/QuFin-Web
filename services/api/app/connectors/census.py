"""US Census Bureau: the Economic Indicators time series API and its release calendar.

The EITS API (https://api.census.gov/data/timeseries/eits/<dataset>) serves each indicator as
rows of (cell_value, time) for one (data type, category, seasonal adjustment) selection. A key is
required (free). Terms of Service (read 9 Dec 2026): the data may be used and displayed; the
Census Bureau's name may identify the source but not imply endorsement; values must not be
altered ("Do not alter the precision of data values") and content must not be modified and still
called the Census Bureau's; the product shows that it "uses the Census Bureau Data API but is not
endorsed or certified by the Census Bureau". The Bureau may block users who exceed its limits and
its acceptable-use text prohibits bots that make requests several times a second; no figure is
stated, so this client asks for one series every two seconds, names itself, and stops for the run
after a 403 or 429 (rule 28). The key travels as a query parameter; the base class keeps it out of
errors and the raw zone.

The calendar (https://www.census.gov/economic-indicators/calendar-listview.html and the 2026
page) is an HTML table of indicator, date, time and period covered; there is no feed, so it is read
once a day with one request per year page.
"""

import html
import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

import httpx

from app.connectors.base import HttpSource, SourceError

API_URL = "https://api.census.gov"
SITE_URL = "https://www.census.gov"
CALENDAR_PAGES = (
    "/economic-indicators/calendar-listview.html",
    "/economic-indicators/calendar-listview-2026.html",
)
_NAME = re.compile(r"^[A-Za-z0-9]+$")
_MONTH = re.compile(r"^(\d{4})-(\d{2})$")
_QUARTER = re.compile(r"^(\d{4})-Q([1-4])$")
_ROW = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
_CELL = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S)
_TAG = re.compile(r"<[^>]+>")


class CensusError(SourceError):
    pass


@dataclass(frozen=True)
class CensusData:
    observations: list[tuple[date, float]]  # oldest first


def parse_period(label: str) -> date:
    """Read "2026-09" as 2026-09-01 and "2026-Q3" as 2026-07-01."""
    month, quarter = _MONTH.fullmatch(label), _QUARTER.fullmatch(label)
    if month:
        return date(int(month[1]), int(month[2]), 1)
    if quarter:
        return date(int(quarter[1]), 3 * int(quarter[2]) - 2, 1)
    raise CensusError(f"census period {label!r} is not a month or a quarter")


class CensusClient(HttpSource):
    source = "census"
    min_interval = 2.0
    error = CensusError

    def __init__(self, api_key: str, base_url: str = API_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 60.0)
        super().__init__(base_url, **kwargs)
        self._api_key = api_key

    def describe_error(self, res: httpx.Response) -> str:
        return res.text[:150].replace(self._api_key, "") or res.reason_phrase

    def series(
        self,
        dataset: str,
        data_type: str,
        category: str,
        seasonally_adjusted: bool,
        start: date | None = None,
        quarterly: bool = False,
    ) -> CensusData:
        """One selection of one dataset (national, as published), oldest first."""
        for part in (dataset, data_type, category):
            if not _NAME.fullmatch(part):
                raise CensusError("not a Census dataset or code")
        begin = start or date(1990, 1, 1)
        first = (
            f"{begin.year}-Q{(begin.month - 1) // 3 + 1}" if quarterly else begin.strftime("%Y-%m")
        )
        params = {
            "get": "cell_value,error_data,time_slot_id",  # time_slot_id: required by most datasets
            "data_type_code": data_type,
            "category_code": category,
            "seasonally_adj": "yes" if seasonally_adjusted else "no",
            "for": "us:*",
            "time": f"from {first}",
            "key": self._api_key,
        }
        body = self.get_json(f"/data/timeseries/eits/{dataset}", params, f"{dataset}-{category}")
        if not isinstance(body, list) or len(body) < 2 or not isinstance(body[0], list):
            raise CensusError(f"census has no data for {dataset} {data_type} {category}")
        head = body[0]
        if "cell_value" not in head or "time" not in head:
            raise CensusError("census response is not in the expected shape")
        value_at, time_at = head.index("cell_value"), head.index("time")
        error_at = head.index("error_data") if "error_data" in head else None
        observations: dict[date, float] = {}
        for row in body[1:]:
            if error_at is not None and row[error_at] == "yes":
                continue  # a standard error, not a value
            raw = str(row[value_at]).replace(",", "").strip()
            if not raw or raw in {"(NA)", "(X)", "(S)"}:
                continue
            try:
                observations[parse_period(str(row[time_at]))] = float(raw)
            except ValueError:
                raise CensusError(f"census value {raw!r} is not a number") from None
        if not observations:
            raise CensusError(f"census has no values for {dataset} {data_type} {category}")
        return CensusData(sorted(observations.items()))


def parse_construction_file(content: bytes, column: int) -> list[tuple[date, float]]:
    """One column of a Census construction spending history workbook (newest month first, labels
    such as `Oct-26p` where p and r mark a preliminary or revised month), oldest first."""
    import io

    import openpyxl

    book = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    out: dict[date, float] = {}
    for row in list(book[book.sheetnames[0]].iter_rows(values_only=True))[4:]:
        if not row or not row[0] or len(row) <= column or row[column] in (None, ""):
            continue
        label = str(row[0]).strip().rstrip("pr")
        try:
            period = datetime.strptime(label, "%b-%y").date().replace(day=1)
            out[period] = float(row[column])
        except ValueError:
            continue
    if not out:
        raise CensusError("census construction file has no monthly values")
    return sorted(out.items())


class CensusCalendarClient(HttpSource):
    """The Census Bureau's economic indicator release schedule (HTML), one page a year."""

    source = "census"
    min_interval = 2.0
    error = CensusError

    def __init__(self, base_url: str = SITE_URL, **kwargs: Any) -> None:
        super().__init__(base_url, **kwargs)

    def construction_file(self, name: str) -> bytes:
        """A construction spending history workbook (seasonally adjusted, monthly, from 1993)."""
        if not re.fullmatch(r"[a-z]+satime", name):
            raise CensusError("not a construction spending file")
        return self.get(f"/construction/c30/xlsx/{name}.xlsx", {}, name).content

    def release_calendar(self) -> list[tuple[str, date]]:
        """(indicator title, release day) of every row of the schedule pages."""
        found: list[tuple[str, date]] = []
        for page in CALENDAR_PAGES:
            try:
                text = self.get(page, {}, page.rsplit("/", 1)[-1]).content.decode(
                    "utf-8", errors="replace"
                )
            except CensusError:
                if self._refused:
                    raise
                continue
            found.extend(parse_calendar(text))
        if not found:
            raise CensusError("census calendar has no releases")
        return found


def parse_calendar(text: str) -> list[tuple[str, date]]:
    rows = []
    for row in _ROW.findall(text):
        cells = [html.unescape(_TAG.sub("", c)).strip() for c in _CELL.findall(row)]
        if len(cells) < 3:
            continue
        try:
            day = datetime.strptime(cells[1], "%B %d, %Y").date()
        except ValueError:
            continue
        rows.append((" ".join(cells[0].split()), day))
    return rows
