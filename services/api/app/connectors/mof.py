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
from collections.abc import Iterable
from datetime import date, datetime
from typing import Any

from app.connectors.base import HttpSource, SourceError
from app.connectors.spreadsheet import TableError, open_table

BASE_URL = "https://www.mof.go.jp"
_DIR = "/english/policy/jgbs/reference/interest_rate/"
HISTORY = _DIR + "historical/jgbcme_all.csv"
CURRENT = _DIR + "jgbcme.csv"
IIP_FILE = "/policy/international_policy/reference/iip/qiipm6.xls"
BOP_SA_MONTHLY = (
    "/policy/international_policy/reference/balance_of_payments/bp_trend/bpnet/sbp/s-a/6s-a-2.csv"
)
_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
_MONTHS = {name: i for i, name in enumerate(_NAMES, 1)}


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


def parse_iip(rows: Iterable[list[str | None]]) -> list[tuple[date, float]]:
    """Quarter-end values of one sheet of the quarterly IIP workbook: the year is written on the
    March row only (`2015/`), the quarter-end month in the next column, the total in column F."""
    out: dict[date, float] = {}
    year: int | None = None
    for row in rows:
        cells = [*row, *([None] * 8)]
        label = (cells[1] or "").strip()
        if label.endswith("/") and label[:-1].isdigit():
            year = int(label[:-1])
        month = (cells[2] or "").strip()
        if year is None or not month.isdigit() or cells[5] is None:
            continue
        try:
            out[date(year, int(month) - 2, 1)] = float(
                cells[5]
            )  # dated by the quarter's first month
        except ValueError:
            raise MofError(f"Unreadable investment position row {year}/{month}") from None
    if not out:
        raise MofError("The Ministry of Finance workbook has no quarterly values")
    return sorted(out.items())


def parse_bop_monthly(text: str, column: int) -> list[tuple[date, float]]:
    """One column of a monthly balance of payments table (Shift-JIS text, 100 million yen).

    Each row is `era-year, Japanese month, year, English month, values...`: the year is on the
    January row only, the English month may end in "(P)" for a preliminary figure.
    """
    out: dict[date, float] = {}
    year: int | None = None
    for row in csv.reader(io.StringIO(text)):
        if len(row) <= max(column, 3):
            continue
        if row[2].strip().isdigit():
            year = int(row[2])
        name = row[3].strip().removesuffix("(P)")
        month = _MONTHS.get(name)
        if year is None or month is None:
            continue
        cell = row[column].replace(",", "").strip()
        if cell in ("", "-"):
            continue
        try:
            out[date(year, month, 1)] = float(cell)
        except ValueError:
            raise MofError(
                f"Unreadable balance of payments value {cell!r} for {name} {year}"
            ) from None
    if not out:
        raise MofError("The Ministry of Finance balance of payments table has no values")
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

    def iip(self, sheet: str, start: date) -> list[tuple[date, float]]:
        """One sheet (Assets, Liabilities, Net) of the quarterly investment position workbook."""
        try:
            table = open_table(self.get(IIP_FILE, {}, "iip-quarterly").content)
            rows = parse_iip(table.rows(sheet))
        except TableError as exc:
            raise MofError(f"The Ministry of Finance workbook is unreadable: {exc}") from None
        return [(d, v) for d, v in rows if d >= start]

    def bop_monthly(self, column: int, start: date) -> list[tuple[date, float]]:
        """One column of the seasonally adjusted monthly balance of payments table."""
        text = self.get(BOP_SA_MONTHLY, {}, "bop-sa-monthly").content.decode("cp932", "replace")
        return [(d, v) for d, v in parse_bop_monthly(text, column) if d >= start]
