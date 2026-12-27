"""National Bank of Ukraine: the long file of its quarterly business outlook survey.

One workbook holds every quarter since 2006. The sheet "main_eng" has a row of quarters
("Q3 2026") and one row per answer, with "…" where a question was not yet asked.
"""

import io
import re
from datetime import date
from typing import Any

import httpx

from app.connectors.base import HttpSource, SourceError
from app.connectors.xlsx_lite import XlsxError, read_rows

SURVEY_FILE = "/files/macro/Q_BOS_long.xlsx"
SHEET = "main_eng"
_QUARTER = re.compile(r"^Q([1-4]) (\d{4})$")


class NbuError(SourceError):
    pass


def parse_survey(data: bytes, row_name: str) -> list[tuple[date, float]]:
    """The quarters of the row named exactly `row_name`, oldest first."""
    try:
        rows = list(read_rows(io.BytesIO(data), SHEET))
    except (XlsxError, KeyError) as exc:
        raise NbuError(f"The survey workbook could not be read: {exc}") from exc
    quarters: dict[int, date] = {}
    for row in rows:
        stamps = {i: _QUARTER.match((text or "").strip()) for i, text in enumerate(row)}
        quarters = {
            i: date(int(m[2]), int(m[1]) * 3 - 2, 1) for i, m in stamps.items() if m is not None
        }
        if quarters:
            break
    named = [r for r in rows if any((text or "").strip() == row_name for text in r[:2])]
    if not quarters or len(named) != 1:
        raise NbuError(f"The survey workbook has {len(named)} rows named {row_name!r}")
    found: list[tuple[date, float]] = []
    for column, quarter in sorted(quarters.items()):
        text = named[0][column] if column < len(named[0]) else None
        if text is None or text.strip() in ("", "…"):
            continue
        try:
            found.append((quarter, float(text)))
        except ValueError as exc:
            raise NbuError(f"{row_name}: {text!r} in {quarter} is not a number") from exc
    return found


class NbuClient(HttpSource):
    source = "nbu"
    min_interval = 1.0  # rule 28: no stated limit; robots.txt allows every page
    error = NbuError

    def __init__(self, base_url: str = "https://bank.gov.ua", **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 60.0)
        super().__init__(base_url, **kwargs)

    def describe_error(self, res: httpx.Response) -> str:
        return res.reason_phrase

    def series(self, row_name: str, start: date) -> list[tuple[date, float]]:
        data = self.get(SURVEY_FILE, {}, "business-outlook-survey").content
        return [(p, v) for p, v in parse_survey(data, row_name) if p >= start]
