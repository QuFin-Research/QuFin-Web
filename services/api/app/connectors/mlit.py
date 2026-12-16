"""Japan MLIT (Ministry of Land, Infrastructure, Transport and Tourism): Real Estate Price Index.

The index page (`/totikensangyo/totikensangyo_tk5_000085.html`) links the latest Excel files in its
"最新データ" table: residential (monthly), commercial (quarterly), and transaction counts. The file
names change with every release, so the page is read first and the links are found by their
order; each workbook is then checked by its own sheet and header text, so a reordered page is an
error and never the wrong series. Terms read 16 Dec 2026 (www.mlit.go.jp/link.html): Public Data
License 1.0, commercial use with the source cited and edited content marked. No robots.txt (404).
"""

import re
from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError
from app.connectors.spreadsheet import TableError, open_table, serial_to_date

BASE_URL = "https://www.mlit.go.jp"
PAGE = "/totikensangyo/totikensangyo_tk5_000085.html"
SHEET = "全国Japan原系列"  # national, not seasonally adjusted (both workbooks)
RESIDENTIAL_HEADER = "不動産価格指数\n（住宅）"
COMMERCIAL_HEADER = "不動産価格指数\n（商業用不動産）"
_LATEST = "最新データ"


class MlitError(SourceError):
    pass


def latest_files(page: str) -> tuple[str, str]:
    """Paths of the latest residential and commercial workbooks, in the page's order."""
    i = page.find(_LATEST)
    links = re.findall(r'href="([^"]+\.xlsx)"', page[i:]) if i >= 0 else []
    if len(links) < 2:
        raise MlitError("The MLIT index page no longer lists the latest Excel files")
    return links[0], links[1]


def parse_residential(rows: list[list[str | None]]) -> list[tuple[date, float]]:
    """Monthly index (2010=100): the date serial in column A, the total residential index in B."""
    if not any((r[1] or "") == RESIDENTIAL_HEADER for r in rows if len(r) > 1):
        raise MlitError("The MLIT residential workbook has no residential price index header")
    out: dict[date, float] = {}
    for r in rows:
        if len(r) < 2 or not r[0] or not r[0].replace(".", "").isdigit() or r[1] is None:
            continue
        try:
            out[serial_to_date(r[0]).replace(day=1)] = float(r[1])
        except (TableError, ValueError):
            raise MlitError(f"Unreadable MLIT residential row {r[0]!r}") from None
    if not out:
        raise MlitError("The MLIT residential workbook has no values")
    return sorted(out.items())


def parse_commercial(rows: list[list[str | None]]) -> list[tuple[date, float]]:
    """Quarterly index (2010=100): year in A, quarter number in B, total commercial index in C.
    Each quarter is dated at its first month."""
    if not any((r[2] or "") == COMMERCIAL_HEADER for r in rows if len(r) > 2):
        raise MlitError("The MLIT commercial workbook has no commercial price index header")
    out: dict[date, float] = {}
    for r in rows:
        if len(r) < 3 or not r[0] or not r[0].isdigit() or not r[1] or r[2] is None:
            continue
        try:
            out[date(int(r[0]), (int(r[1]) - 1) * 3 + 1, 1)] = float(r[2])
        except ValueError:
            raise MlitError(f"Unreadable MLIT commercial row {r[0]!r} {r[1]!r}") from None
    if not out:
        raise MlitError("The MLIT commercial workbook has no values")
    return sorted(out.items())


class MlitClient(HttpSource):
    source = "mlit"
    min_interval = 3.0
    error = MlitError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 90.0)
        super().__init__(base_url, **kwargs)

    def _sheet(self, path: str, name: str, sheet: str) -> list[list[str | None]]:
        try:
            table = open_table(self.get(path, {}, name).content)
            if sheet not in table.sheets():
                raise MlitError(f"The MLIT workbook has no sheet {sheet!r}")
            return list(table.rows(sheet))
        except TableError as exc:
            raise MlitError(f"The MLIT workbook is unreadable: {exc}") from None

    def residential(self, start: date) -> list[tuple[date, float]]:
        page = self.get(PAGE, {}, "price-index-page").content.decode("utf-8", "replace")
        path, _ = latest_files(page)
        rows = parse_residential(self._sheet(path, "residential-index", SHEET))
        return [(d, v) for d, v in rows if d >= start]

    def commercial(self, start: date) -> list[tuple[date, float]]:
        page = self.get(PAGE, {}, "price-index-page").content.decode("utf-8", "replace")
        _, path = latest_files(page)
        rows = parse_commercial(self._sheet(path, "commercial-index", SHEET))
        return [(d, v) for d, v in rows if d >= start]
