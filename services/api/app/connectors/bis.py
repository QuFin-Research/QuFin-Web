"""BIS Data Portal connector (SDMX REST API v2, keyless): https://data.bis.org

Policy rates, effective exchange rates and credit-to-GDP for economies FRED carries only late.
Use is free provided the BIS is cited as the source (https://data.bis.org/help/legal).

One request returns many economies at once (the key joins areas with "+"); each comes back as a
series whose REF_AREA dimension names it. The v2 API answers SDMX-JSON only when asked for it in
the Accept header, and the terms ask users to use the latest API version.
"""

import hashlib
import re
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from typing import Any

from app.connectors.base import HttpSource
from app.connectors.sdmx import (
    SdmxClient,
    SdmxError,
    SdmxSeries,
    _check_identifier,
    parse_all,
)

BASE_URL = "https://stats.bis.org/api/v2"
DATAFLOW_VERSION = "1.0"


class BisClient(SdmxClient):
    source = "bis"
    min_interval = 1.0  # rule 28: no published limit; one request per measure

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 120.0)
        kwargs.setdefault("headers", {"Accept": "application/vnd.sdmx.data+json;version=1.0.0"})
        super().__init__(base_url, **kwargs)

    def _data(self, flow: str, key: str, start: date | None) -> dict:
        return self._fetch(flow, key, start, DATAFLOW_VERSION)

    def _fetch(self, flow: str, key: str, start: date | None, version: str) -> dict:
        _check_identifier(flow, "_")
        _check_identifier(key, "._+*")
        _check_identifier(version, ".")
        params = {"startPeriod": start.isoformat()} if start is not None else {}
        # The key can hold dozens of areas: a short hash keeps the raw-zone file name usable.
        name = f"{flow}-{hashlib.sha256(f'{version}/{key}'.encode()).hexdigest()[:8]}"
        path = f"/data/dataflow/BIS/{flow}/{version}/{key}"
        return self.get_json(path, params, name)

    def as_of(self, flow: str) -> datetime | None:
        """When the answer was written, if it is a file rather than the live service."""
        return None

    def many(
        self, flow: str, key: str, start: date | None = None, version: str = DATAFLOW_VERSION
    ) -> list[SdmxSeries]:
        """Every series the key selects (one per economy), each with its dimensions.

        `version` is the dataflow's own: most are 1.0, total credit (`WS_TC`) is 2.0.
        """
        return parse_all(flow, key, self._fetch(flow, key, start, version))


FEED_PATH = "/feed.xml"
_ITEM = re.compile(r"<item>(.*?)</item>", re.S)
_TITLE = re.compile(r"<title><!\[CDATA\[(.*?)\]\]></title>", re.S)
_PUBDATE = re.compile(r"<pubDate>(.*?)</pubDate>")


class BisCalendarClient(HttpSource):
    """The BIS release calendar, an RSS feed on the data portal (read 10 Dec 2026): each item is
    a publication with its date and time in GMT, and the page says data are released no later than
    that moment. One request gives the whole calendar."""

    source = "bis"
    min_interval = 1.0
    error = SdmxError

    def __init__(self, base_url: str = "https://data.bis.org", **kwargs: Any) -> None:
        super().__init__(base_url, **kwargs)

    def release_moments(self) -> list[tuple[str, datetime]]:
        """(title, release moment in UTC) of every item in the feed."""
        text = self.get(FEED_PATH, {}, "release-calendar").content.decode("utf-8", errors="replace")
        items = parse_release_feed(text)
        if not items:
            raise SdmxError("bis calendar has no releases")
        return items


def parse_release_feed(text: str) -> list[tuple[str, datetime]]:
    found = []
    for item in _ITEM.findall(text):
        title, stamp = _TITLE.search(item), _PUBDATE.search(item)
        if not title or not stamp:
            continue
        try:
            at = parsedate_to_datetime(stamp.group(1)).astimezone(UTC)
        except (TypeError, ValueError):
            continue
        found.append((title.group(1).strip(), at))
    return found
