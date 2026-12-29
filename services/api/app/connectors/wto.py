"""WTO Timeseries API v1 (free key): https://api.wto.org/timeseries/v1

One request returns one indicator for many economies and years. The subscription page (read
29 Dec 2026) allows 10 calls a second and 10,000 an hour, and one call a second for `data`; this
client waits two seconds between requests and stops for the run after a 403 or 429 (rule 28).
The key travels in a header, so it is never in an address, an error or the raw zone.

The replies are not always UTF-8: names such as Türkiye arrive in Windows-1252.
"""

import json
import re
from collections.abc import Sequence
from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://api.wto.org/timeseries/v1"
KEY_HEADER = "Ocp-Apim-Subscription-Key"
MAX_ROWS = 100_000
WORLD = "000"
_CODE = re.compile(r"^[A-Z0-9_]+$")
_REPORTER = re.compile(r"^[0-9A-Z]{3}$")
_MONTH = {"A": 1, "Q1": 1, "Q2": 4, "Q3": 7, "Q4": 10}


class WtoError(SourceError):
    pass


class WtoClient(HttpSource):
    source = "wto"
    min_interval = 2.0
    error = WtoError

    def __init__(self, api_key: str, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 120.0)
        super().__init__(base_url, headers={KEY_HEADER: api_key}, **kwargs)
        # Replies of this run, so reading many series of one indicator asks the WTO once.
        self._read: dict[tuple[str, tuple[str, ...], int], dict[str, list[tuple[date, float]]]] = {}

    def indicator(
        self, code: str, reporters: Sequence[str], start: date
    ) -> dict[str, list[tuple[date, float]]]:
        """Values of one indicator with the world as partner, by reporter code, oldest first."""
        if not _CODE.fullmatch(code) or not all(_REPORTER.fullmatch(r) for r in reporters):
            raise WtoError("Not a valid WTO indicator or economy code")
        if not reporters:
            raise WtoError("Ask for at least one economy")
        asked = (code, tuple(reporters), start.year)
        if asked in self._read:
            return self._read[asked]
        res = self.get(
            "/data",
            {
                "i": code,
                "r": ",".join(reporters),
                "ps": f"{start.year}-{date.today().year}",
                "fmt": "json",
                "mode": "full",
                "lang": 1,
                "meta": "false",
                "max": MAX_ROWS,
                "off": 0,
            },
            code,
        )
        if not res.content.strip():
            raise WtoError(f"the WTO returned nothing for {code}")
        try:
            text = res.content.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = res.content.decode("cp1252", errors="replace")
        try:
            rows = json.loads(text)["Dataset"]
        except (ValueError, KeyError, TypeError):
            raise WtoError(f"the WTO returned an unexpected message for {code}") from None
        if len(rows) >= MAX_ROWS:
            raise WtoError(f"the WTO cut the reply for {code} at {MAX_ROWS} rows")
        found: dict[str, dict[date, float]] = {r: {} for r in reporters}
        for row in rows:
            reporter = row.get("ReportingEconomyCode")
            # The European Union also has rows for trade inside and outside the bloc.
            if reporter not in found or (row.get("PartnerEconomyCode") or WORLD) != WORLD:
                continue
            if row.get("Value") is None:
                continue
            month = _MONTH.get(row.get("PeriodCode"))
            if month is None:
                raise WtoError(f"{code}: unknown period {row.get('PeriodCode')!r}")
            period = date(int(row["Year"]), month, 1)
            if period in found[reporter]:
                raise WtoError(f"{code}: two values for {reporter} in {period}")
            found[reporter][period] = float(row["Value"])
        self._read[asked] = {r: sorted(v.items()) for r, v in found.items()}
        return self._read[asked]
