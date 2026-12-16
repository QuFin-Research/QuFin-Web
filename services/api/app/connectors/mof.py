"""Japan Ministry of Finance: the JGB interest-rate table (benchmark yields, 1 to 40 years).

Two CSV files, no key: the history since 24 Sep 1974
(`/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv`, updated each month
end) and the current month (`.../interest_rate/jgbcme.csv`, updated each business day). Both start
with a title row, then a `Date,1Y,2Y,...` header, dates as `2026/12/1`, `-` where a maturity does
not exist yet. The site has no robots.txt (404, read 16 Dec 2026). Terms read 16 Dec 2026
(www.mof.go.jp/english/about_mof/notice): Public Data License 1.0 (commercial use allowed with
attribution, compatible with CC BY 4.0).
"""

import csv
import io
from datetime import date, datetime
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://www.mof.go.jp"
_DIR = "/english/policy/jgbs/reference/interest_rate/"
HISTORY = _DIR + "historical/jgbcme_all.csv"
CURRENT = _DIR + "jgbcme.csv"


class MofError(SourceError):
    pass


def parse_table(text: str, column: str) -> list[tuple[date, float]]:
    """One maturity column ("2Y") as (date, percent), oldest first."""
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    header = next((i for i, r in enumerate(rows) if r and r[0].strip() == "Date"), None)
    if header is None:
        raise MofError("The Ministry of Finance table has no Date header")
    names = [c.strip() for c in rows[header]]
    if column not in names:
        raise MofError(f"The Ministry of Finance table has no {column} column")
    col = names.index(column)
    out: dict[date, float] = {}
    for r in rows[header + 1 :]:
        if not r or not r[0].strip()[:1].isdigit():
            continue  # blank lines and the cache note at the foot of the current file
        try:
            day = datetime.strptime(r[0].strip(), "%Y/%m/%d").date()
        except ValueError:
            raise MofError(f"Unreadable date {r[0]!r} in the Ministry of Finance table") from None
        cell = r[col].strip() if col < len(r) else ""
        if cell in ("", "-"):
            continue
        try:
            out[day] = float(cell)
        except ValueError:
            raise MofError(f"Unreadable rate {cell!r} on {day}") from None
    return sorted(out.items())


class MofClient(HttpSource):
    source = "mof"
    min_interval = 2.0  # rule 28: no limit stated; two files, two seconds apart
    error = MofError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 90.0)
        super().__init__(base_url, **kwargs)

    def jgb_yield(self, column: str, start: date) -> list[tuple[date, float]]:
        """The maturity's yield for each day from `start`: history, then the current month."""
        merged = dict(parse_table(self.get(HISTORY, {}, "jgb-history").text, column))
        merged.update(parse_table(self.get(CURRENT, {}, "jgb-current").text, column))
        if not merged:
            raise MofError("The Ministry of Finance table has no values")
        return sorted((d, v) for d, v in merged.items() if d >= start)
