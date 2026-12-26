"""China's monthly release pages (National Bureau of Statistics, HTML, keyless).

`/english/PressRelease/` lists the latest releases, about fifteen a page (`index_1.html` and on),
and each release has one table whose headline row gives the month's figure. Read 26 Dec 2026: the
site has no robots.txt. Terms (read the same day): quoting is welcome for news or free public
information, naming the website, without altering the figures.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from html import unescape
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://www.stats.gov.cn"
FOLDER = "/english/PressRelease/"
MAX_LIST_PAGES = 40
_MONTHS = (
    "January", "February", "March", "April", "May", "June", "July", "August", "September",
    "October", "November", "December",
)  # fmt: skip
_TITLE = {
    "industry": re.compile(r"Industrial Production Operation", re.I),
    "retail": re.compile(r"Total Retail Sales of Consumer Goods", re.I),
}
_ROW = {
    "industry": re.compile(r"^Value[- ]added of Indust\w+(?: Enterprises)? Above ", re.I),
    "retail": re.compile(r"^Total retail sales of consumer goods$", re.I),
}
_LINK = re.compile(r'<a[^>]*href="\./(\d{6}/t(\d{8})_\d+)\.html"[^>]*>(.*?)</a>', re.S)
_STAMP = re.compile(r"\b(20\d\d-\d\d-\d\d) \d\d:\d\d\b")


class NbsError(SourceError):
    pass


@dataclass(frozen=True)
class Release:
    period: date  # the last month covered
    published: date
    value: float  # percent for output; 100 million yuan for retail sales
    two_months: bool  # January and February together


def _text(fragment: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def period_of(title: str) -> tuple[date, bool] | None:
    """The last month a title names, and whether it covers January and February together."""
    year = re.search(r"\b20\d\d\b", title)
    if year is None:
        return None
    named = [i for i, name in enumerate(_MONTHS, 1) if re.search(rf"\b{name}\b", title)]
    if not named and re.search(r"\bFirst Half\b", title, re.I):
        named = [6]
    if not named:
        return None
    return date(int(year[0]), named[-1], 1), named == [1, 2]


def parse_list(html: str, kind: str) -> tuple[dict[date, str], date | None]:
    """The releases of one kind on a list page, and the oldest day the page reaches."""
    found: dict[date, str] = {}
    oldest: date | None = None
    for path, day, label in _LINK.findall(html):
        listed = date(int(day[:4]), int(day[4:6]), int(day[6:]))
        oldest = listed if oldest is None else min(oldest, listed)
        title = _text(label)
        named = period_of(title) if _TITLE[kind].search(title) else None
        if named is not None:
            found[named[0]] = path
    return found, oldest


def parse_release(html: str, kind: str, expected: date) -> Release:
    """The headline figure of one release. Anything unexpected raises: no figure is guessed."""
    heading = re.search(r"(?is)<title>(.*?)</title>", html)
    title = _text(heading[1]) if heading else ""
    named = period_of(title) if _TITLE[kind].search(title) else None
    if named is None or named[0] != expected:
        raise NbsError(f"NBS page for {expected:%Y-%m} is titled {title[:80]!r}")
    stamp = _STAMP.search(_text(re.sub(r"(?is)<(script|style).*?</\1>", " ", html)))
    if stamp is None:
        raise NbsError(f"NBS page for {expected:%Y-%m} has no publication time")
    for row in re.findall(r"(?is)<tr.*?</tr>", html):
        cells = [_text(c) for c in re.findall(r"(?is)<t[dh].*?</t[dh]>", row)]
        if len(cells) < 3 or not _ROW[kind].search(cells[0]):
            continue
        # Columns: the month's amount and growth, then the same for the year to date.
        raw = cells[2] if kind == "industry" else cells[1]
        try:
            value = float(raw.replace(",", ""))
        except ValueError:
            raise NbsError(f"NBS figure for {expected:%Y-%m} is not a number: {raw!r}") from None
        return Release(expected, date.fromisoformat(stamp[1]), value, named[1])
    raise NbsError(f"NBS page for {expected:%Y-%m} has no headline row")


class NbsClient(HttpSource):
    source = "nbs"
    min_interval = 1.5
    error = NbsError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 60.0)
        super().__init__(base_url, **kwargs)

    def _page(self, name: str) -> str:
        res = self.get(f"{FOLDER}{name}", {}, name or "index")
        return res.content.decode("utf-8", "replace")

    def releases(self, kind: str, start: date, known: Mapping[str, str]) -> list[Release]:
        """Every release from `start` on: the known pages, then whatever the list has since."""
        pages = {date(int(k[:4]), int(k[5:]), 1): path for k, path in known.items()}
        reach = max(start, max(pages)) if pages else start
        for n in range(MAX_LIST_PAGES):
            listed, oldest = parse_list(self._page("" if n == 0 else f"index_{n}.html"), kind)
            if oldest is None:
                raise NbsError("The NBS release list holds no releases")
            pages.update({p: path for p, path in listed.items() if p not in pages})
            if oldest <= reach or reach in listed:
                break
        wanted = sorted(p for p in pages if p >= start)
        return [parse_release(self._page(f"{pages[p]}.html"), kind, p) for p in wanted]
