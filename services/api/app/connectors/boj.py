"""Bank of Japan Time-Series Data Search: producer prices (PR01), and the older periods of Japan's
balance of payments and investment position (BP01), which the Ministry of Finance's own files no
longer carry.

Official API, no key: `/api/v1/getDataCode?db=BP01&code=...`. The site has no robots.txt (404) and
states no rate limit, only that access must not be excessive (API notice, read 25 Dec 2026).
Terms: copying with the source named, except for commercial purposes; a service that uses the API
shows the credit in `app/data/credits.py`. The Bank compiles the BP01 statistics for the Ministry.
"""

from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://www.stat-search.boj.or.jp"
PATH = "/api/v1/getDataCode"


class BojError(SourceError):
    pass


def parse(body: dict, code: str, quarterly: bool) -> list[tuple[date, float]]:
    """One series, oldest first. A survey date is `198501`: year and month, or year and quarter."""
    found = [r for r in body.get("RESULTSET") or [] if r.get("SERIES_CODE") == code]
    if len(found) != 1:
        raise BojError(f"The Bank of Japan returned no series {code}")
    expected = "QUARTERLY" if quarterly else "MONTHLY"
    if found[0].get("FREQUENCY") != expected:
        raise BojError(f"{code} is {found[0].get('FREQUENCY')}, not {expected}")
    values = found[0].get("VALUES") or {}
    out: dict[date, float] = {}
    pairs = zip(values.get("SURVEY_DATES") or [], values.get("VALUES") or [], strict=True)
    for when, value in pairs:
        if value is None:
            continue
        try:
            year, part = divmod(int(when), 100)
            out[date(year, part * 3 - 2 if quarterly else part, 1)] = float(value)
        except ValueError:
            raise BojError(f"Unreadable Bank of Japan value {when}: {value}") from None
    if not out:
        raise BojError(f"The Bank of Japan has no values for {code}")
    return sorted(out.items())


class BojClient(HttpSource):
    source = "boj"
    min_interval = 2.0  # rule 28: no limit stated
    error = BojError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 60.0)
        super().__init__(base_url, **kwargs)

    def series(
        self, code: str, start: date, quarterly: bool, db: str = "BP01"
    ) -> list[tuple[date, float]]:
        params = {"format": "json", "lang": "en", "db": db, "code": code}
        rows = parse(self.get_json(PATH, params, code), code, quarterly)
        return [(p, v) for p, v in rows if p >= start]
