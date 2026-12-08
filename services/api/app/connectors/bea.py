"""BEA (Bureau of Economic Analysis): its own release-date file, read without a key.

https://apps.bea.gov/API/signup/release_dates.json lists the moment of each BEA release (UTC,
ISO 8601), read on 9 Dec 2026. It is the publisher's own schedule (rule 9), published for the API's
users. The API Terms of Service (https://apps.bea.gov/API/_pdf/bea_api_tos.pdf) allow services that
search, display and analyse BEA data, forbid implying BEA's endorsement and forbid altering content
while still naming BEA as its source. This client asks for one small file and stops for the run
after a 403 or 429 (rule 28).
"""

from datetime import UTC, datetime

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://apps.bea.gov"
PATH = "/API/signup/release_dates.json"


class BeaError(SourceError):
    pass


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
