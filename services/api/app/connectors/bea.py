"""BEA (Bureau of Economic Analysis): its own release-date file, read without a key.

https://apps.bea.gov/API/signup/release_dates.json lists the moment of each BEA release (UTC,
ISO 8601), read on 9 Dec 2026. It is the publisher's own schedule (rule 9), published for the API's
users. The API Terms of Service (https://apps.bea.gov/API/_pdf/bea_api_tos.pdf) allow services that
search, display and analyse BEA data, forbid implying BEA's endorsement and forbid altering content
while still naming BEA as its source. This client asks for one small file and stops for the run
after a 403 or 429 (rule 28).
"""

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

import httpx

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://apps.bea.gov"
PATH = "/API/signup/release_dates.json"
API_PATH = "/api/data/"
_QUARTER = re.compile(r"^(\d{4})Q([1-4])$")
_NAME = re.compile(r"^[A-Za-z0-9]+$")


class BeaError(SourceError):
    pass


@dataclass(frozen=True)
class BeaData:
    title: str
    units: str
    observations: list[tuple[date, float]]  # oldest first


class BeaClient(HttpSource):
    """The BEA Data API (free key): international transactions (ITA) and the international
    investment position (IIP), national totals, quarterly.

    Terms (API Terms of Service, read 9 Dec 2026): the data may be searched, displayed and
    analysed; BEA's name may identify the source but not imply endorsement; content must not be
    modified and still called BEA's; the product shows that it "is not endorsed or certified by
    BEA". BEA may block a user who exceeds or circumvents its limits; the pages read state no
    figure, so this client asks for one series every two seconds, names itself, and stops for the
    run after a 403 or 429 (rule 28). The key travels as a query parameter; the base class keeps
    it out of errors and the raw zone.
    """

    source = "bea"
    min_interval = 2.0
    error = BeaError

    def __init__(self, api_key: str, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 60.0)
        super().__init__(base_url, **kwargs)
        self._api_key = api_key

    def describe_error(self, res: httpx.Response) -> str:
        return res.reason_phrase

    def _data(self, params: dict[str, str], name: str, start: date | None) -> BeaData:
        query = {**params, "UserID": self._api_key, "Method": "GetData", "ResultFormat": "JSON"}
        body = self.get_json(API_PATH, query, name)
        api = body.get("BEAAPI") if isinstance(body, dict) else None
        if not isinstance(api, dict):
            raise BeaError("bea response is not in the expected shape")
        error = api.get("Error") or (api.get("Results") or {}).get("Error")
        if error:
            detail = error.get("APIErrorDescription") if isinstance(error, dict) else error
            raise BeaError(f"bea refused the request: {str(detail)[:150]}")
        rows = (api.get("Results") or {}).get("Data") or []
        if not rows:
            raise BeaError(f"bea has no data for {name}")
        observations: list[tuple[date, float]] = []
        for row in rows:
            match = _QUARTER.fullmatch(str(row.get("TimePeriod", "")))
            if match is None:
                raise BeaError(f"bea period {row.get('TimePeriod')!r} is not a quarter")
            if (row.get("CL_UNIT"), str(row.get("UNIT_MULT"))) != ("USD", "6"):
                raise BeaError("bea unit is not millions of US dollars")
            period = date(int(match[1]), 3 * int(match[2]) - 2, 1)
            raw = str(row.get("DataValue", "")).replace(",", "").strip()
            if not raw or (start is not None and period < start):
                continue
            try:
                observations.append((period, float(raw)))
            except ValueError:
                raise BeaError(f"bea value {raw!r} is not a number") from None
        title = str(rows[0].get("TimeSeriesDescription", ""))
        return BeaData(title, "Millions of Dollars", sorted(observations))

    def ita(self, indicator: str, start: date | None = None) -> BeaData:
        """One international transactions indicator, quarterly, seasonally adjusted."""
        if not _NAME.fullmatch(indicator):
            raise BeaError("not a BEA indicator code")
        params = {
            "DatasetName": "ITA",
            "Indicator": indicator,
            "AreaOrCountry": "AllCountries",
            "Frequency": "QSA",
            "Year": "ALL",
        }
        return self._data(params, f"ita-{indicator}", start)

    def iip(self, investment: str, start: date | None = None) -> BeaData:
        """One international investment position (end of quarter), not seasonally adjusted."""
        if not _NAME.fullmatch(investment):
            raise BeaError("not a BEA investment type")
        params = {
            "DatasetName": "IIP",
            "TypeOfInvestment": investment,
            "Component": "Pos",
            "Frequency": "QNSA",
            "Year": "ALL",
        }
        return self._data(params, f"iip-{investment}", start)


class BeaCalendarClient(HttpSource):
    source = "bea"
    min_interval = 2.0
    error = BeaError

    def __init__(self, base_url: str = BASE_URL, **kwargs: object) -> None:
        super().__init__(base_url, **kwargs)  # type: ignore[arg-type]

    def release_moments(self) -> dict[str, list[datetime]]:
        """{release title: its moments in UTC, oldest first, without repeats}."""
        data = self.get_json(PATH, {}, "release-dates")
        if not isinstance(data, dict):
            raise BeaError("bea release dates are not in the expected shape")
        found: dict[str, list[datetime]] = {}
        for title, entry in data.items():
            if not isinstance(entry, dict):
                continue  # the file's own "file_last_updated" stamp
            moments = set()
            for text in entry.get("release_dates", []):
                try:
                    moments.add(datetime.fromisoformat(text).astimezone(UTC))
                except (TypeError, ValueError):
                    continue
            found[title] = sorted(moments)
        return found
