"""Treasury Fiscal Data connector (Bureau of the Fiscal Service), keyless.

Used for what FRED does not carry, from the original producer (rule 38): the daily Debt to the
Penny, the monthly
average interest rates on Treasury securities and the monthly interest expense on the public
debt. The API serves current values only, with no vintages.
https://fiscaldata.treasury.gov/api-documentation/
"""

import html
import re
from collections import defaultdict
from datetime import date, datetime
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service"
PAGE_SIZE = 10000

DEBT_TO_PENNY = "/v2/accounting/od/debt_to_penny"
AVG_INTEREST_RATES = "/v2/accounting/od/avg_interest_rates"
INTEREST_EXPENSE = "/v2/accounting/od/interest_expense"


# The weekly U.S. International Reserve Position: one HTML page a week, no API or file. Treasury's
# robots.txt allows every path and no page states terms; US government work is public domain (the
# register's standard for this class). At most two requests a second, and after the first load
# only the weeks not yet held.
RESERVES_INDEX = "https://home.treasury.gov/data/us-international-reserve-position"
_RESERVES_LINK = re.compile(r"us-international-reserve-position/(\d{2})(\d{2})(\d{4})")
_ROW = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
_CELL = re.compile(r"<t[hd][^>]*>(.*?)</t[hd]>", re.S)
_TAG = re.compile(r"<[^>]+>")
_PAGE_DATE = re.compile(r"([A-Z][a-z]+ \d{1,2}, ?\d{4})")
# Treasury's index links 17 Jul 2019, a page that does not exist (404); the page of 19 Jul 2019
# exists, states that date and is not in the index (checked 15 Dec 2026). Every other link works.
INDEX_TYPOS = {date(2019, 7, 17): date(2019, 7, 19)}


class TreasuryError(SourceError):
    pass


def _month(record_date: str) -> date:
    """Monthly records are dated at month end; QuFin dates months by their first day."""
    d = date.fromisoformat(record_date)
    return d.replace(day=1)


def _text(cell: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(_TAG.sub(" ", cell)).replace("\xa0", " ")).strip()


def _amount(cells: list[str]) -> float | None:
    """The last figure in a row (the total column), or None when the row has none."""
    for cell in reversed(cells[1:]):
        digits = "".join(cell.replace("$", "").replace(",", "").split())  # "$242, 305" occurs
        if digits:
            try:
                return float(digits)
            except ValueError:
                return None
    return None


def page_date(page: str) -> date | None:
    """The week a page states for itself, e.g. "December 4, 2026"."""
    text = _text(page)  # the first date after the table's heading, in either page layout
    start = text.find("foreign currency assets")
    m = _PAGE_DATE.search(text, max(start, 0))
    if m is None:
        return None
    try:
        return datetime.strptime(
            m.group(1).replace(", ", ",").replace(",", ", "), "%B %d, %Y"
        ).date()
    except ValueError:
        return None


def _week_of(linked: date, stated: date | None, name: str) -> date:
    """The week a page reports. Treasury's own pages disagree with their links 13 times in 762:
    a wrong year or day in the text of a page whose link is a Friday (2014-01-10, 2016-01-08,
    2017-01-27, 2017-02-03, 2022-01-14), or a link dated a few days after the Friday the page
    states (2014-06-26, 2019-03-07, 2020-05-05, 2022-02-15, 2018-05-28, 2026-05-26). Weeks end on
    Fridays, so the one of the two that is a Friday is the week; anything else is refused."""
    if stated == linked:
        return linked
    friday = 4
    if linked.weekday() == friday and (stated is None or stated.weekday() != friday):
        return linked
    if stated is not None and stated.weekday() == friday and linked.weekday() != friday:
        return stated
    raise TreasuryError(f"Treasury's reserve position page {name} states another week")


def parse_reserve_position(page: str) -> tuple[float, float]:
    """(official reserve assets, gold) in US millions from one weekly page.

    Gold is carried at its statutory book value (261.499 million ounces, $11,041 million), so
    the difference is exactly the foreign currency, IMF reserve position and SDR components.
    """
    total = gold = None
    for row in _ROW.findall(page):
        cells = [_text(c) for c in _CELL.findall(row)]
        if not cells:
            continue
        label = cells[0].lower()
        if total is None and label.startswith("a. official reserve assets"):
            total = _amount(cells)
        elif gold is None and label.startswith("(4) gold"):
            gold = _amount(cells)
    if total is None or gold is None:
        raise TreasuryError("Treasury's reserve position page has no total or no gold line")
    return total, gold


class TreasuryClient(HttpSource):
    source = "treasury"
    min_interval = 0.5  # rule 28: no published limit
    error = TreasuryError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        super().__init__(base_url, **kwargs)

    def describe_error(self, res: Any) -> str:
        try:
            body = res.json()
            return str(body.get("message") or body.get("error") or res.reason_phrase)
        except ValueError:
            return res.reason_phrase

    def _records(self, path: str, start: date, filters: str = "") -> list[dict]:
        where = f"record_date:gte:{start.isoformat()}" + (f",{filters}" if filters else "")
        rows: list[dict] = []
        page = 1
        while True:
            body = self.get_json(
                path,
                {
                    "filter": where,
                    "sort": "record_date",
                    "page[size]": PAGE_SIZE,
                    "page[number]": page,
                },
                f"{path.rsplit('/', 1)[-1]}-{start.isoformat()}-{page}",
            )
            data = body.get("data") or []
            rows.extend(data)
            try:
                total_pages = int(str((body.get("meta") or {}).get("total-pages")))
            except (TypeError, ValueError):
                total_pages = 1
            # Without page metadata, a full page means there may be more.
            if page >= total_pages and len(data) < PAGE_SIZE:
                return rows
            page += 1

    def total_public_debt(self, start: date) -> list[tuple[date, float]]:
        """Total public debt outstanding in dollars, each business day."""
        rows = self._records(DEBT_TO_PENNY, start)
        return [
            (date.fromisoformat(r["record_date"]), float(r["tot_pub_debt_out_amt"])) for r in rows
        ]

    def average_interest_rate(self, security: str, start: date) -> list[tuple[date, float]]:
        """Average interest rate (percent) on one security class, e.g. "Total Marketable"."""
        if not security.replace(" ", "").replace("-", "").isalnum():
            raise TreasuryError(f"Invalid security description {security!r}")
        rows = self._records(AVG_INTEREST_RATES, start, f"security_desc:eq:{security}")
        if not rows:
            raise TreasuryError(f"Treasury has no average interest rate for {security!r}")
        return [(_month(r["record_date"]), float(r["avg_interest_rate_amt"])) for r in rows]

    def reserves_excluding_gold(self, start: date) -> list[tuple[date, float]]:
        """Official reserves except gold in US millions for each week ending on or after `start`.

        Fetches the index of weekly pages, then each page from `start`: a page that cannot be read
        stops the load, so a series is never stored with a silent hole.
        """
        index = self.get(RESERVES_INDEX, {}, "reserve-position-index").text
        linked = {date(int(y), int(m), int(d)) for m, d, y in _RESERVES_LINK.findall(index)}
        weeks = sorted({INDEX_TYPOS.get(w, w) for w in linked})
        found: dict[date, tuple[float, date]] = {}  # week -> (reserves except gold, page date)
        for linked_week in (w for w in weeks if w >= start):
            name = f"{linked_week.month:02d}{linked_week.day:02d}{linked_week.year}"
            page = self.get(f"{RESERVES_INDEX}/{name}", {}, f"reserve-position-{name}").text
            week = _week_of(linked_week, page_date(page), name)
            total, gold = parse_reserve_position(page)
            # Two pages claiming one week with different figures (28 May 2018 repeats the date of
            # 25 May): keep the page whose own link carries the week.
            if week in found and found[week][0] != total - gold and linked_week != week:
                continue
            found[week] = (total - gold, linked_week)
        out = sorted((week, value) for week, (value, _link) in found.items())
        if not out:
            raise TreasuryError("Treasury lists no reserve position pages")
        return out

    def interest_expense(self, start: date) -> list[tuple[date, float]]:
        """Monthly interest expense on the public debt in dollars: the sum of every line.

        The dataset has no total row; its lines sum to Treasury's published totals (FY2024:
        $1,133.0 billion, checked 5 Nov 2026).
        """
        totals: dict[date, float] = defaultdict(float)
        for r in self._records(INTEREST_EXPENSE, start):
            totals[_month(r["record_date"])] += float(r["month_expense_amt"] or 0)
        return sorted(totals.items())
