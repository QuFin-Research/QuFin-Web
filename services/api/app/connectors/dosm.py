"""Department of Statistics Malaysia, seasonally adjusted trade volume indices (keyless files).

Two files of the department carry the same series, 2010 = 100, and are read together (rule 47):

- `https://storage.dosm.gov.my/trade/tradeidx_sa.csv`: every month from January 2015, but on
  29 Dec 2026 it ended in December 2025, a year behind the releases.
- The Excel file "Export & Import Seasonal Adjustment" on the page of each monthly release: about
  three years up to the newest month. The release calendar
  (`/portal-main/arc?search_year=&search_month=`) leads to the page and the page to the file.

The two are compared over the months they share: on 29 Dec 2026 only revisions of 2024 and 2025 set
them apart, by 2.2% at most, and the newest file counts. A larger or a general difference stops the
load. The figures printed in the releases of January to September 2026
were wrong for imports (168.8 in January against 236.9 in December); the file of November 2026
holds the corrected ones, so older releases are never read.

Licence: CC BY 4.0 (https://open.dosm.gov.my/data-catalogue/tradeidx_sa). www.dosm.gov.my allows
all programs (robots.txt, `Disallow:` empty, read 29 Dec 2026); the file storage has no robots.txt
(404). This client waits 15 seconds between requests (rule 28).
"""

import csv
import io
import re
from datetime import date
from html import unescape
from statistics import median
from typing import Any

import openpyxl

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://storage.dosm.gov.my"
PATH = "/trade/tradeidx_sa.csv"
PORTAL = "https://www.dosm.gov.my"
CALENDAR = f"{PORTAL}/portal-main/arc"
RELEASE = re.compile(r'href="(/portal-main/release-content/malaysia-external-trade-indices-[^"]+)"')
FILE = re.compile(
    r'href="([^"]*release-document-log\?release_document_id=\d+)"[^>]*>\s*'
    r"Export & Import Seasonal Adjustment"
)
SHEETS = {"exports_volume_sa": "Exports", "imports_volume_sa": "Imports"}
MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
MONTHS_BACK = 3  # a release month without one is followed by an older release, no further
REVISED, USUAL = 0.05, 0.005  # the most one month may be revised by, and the middle one of all


class DosmError(SourceError):
    pass


def parse_table(text: str, column: str) -> dict[date, float]:
    reader = csv.DictReader(io.StringIO(text))
    if not {"date", column} <= set(reader.fieldnames or ()):
        raise DosmError(f"The trade index file has no column {column!r}")
    out: dict[date, float] = {}
    for row in reader:
        if not row[column]:
            continue
        try:
            period, value = date.fromisoformat(row["date"]), float(row[column])
        except ValueError:
            raise DosmError(f"The trade index file has a bad row for {row['date']!r}") from None
        if period in out:
            raise DosmError(f"The trade index file gives {period} twice")
        out[period] = value
    if not out:
        raise DosmError(f"The trade index file has no values in {column!r}")
    return out


def parse_workbook(content: bytes, column: str) -> dict[date, float]:
    """The adjusted column of the sheet, found by its heading; the year stands on January's row."""
    try:
        book = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:
        raise DosmError(f"The seasonal adjustment file cannot be read: {exc}") from None
    sheets = [s for s in book.worksheets if SHEETS[column] in s.title]
    if len(sheets) != 1:
        raise DosmError(f"The seasonal adjustment file has {len(sheets)} {SHEETS[column]} sheets")
    rows = [tuple(r) for r in sheets[0].iter_rows(values_only=True)]
    heads = " ".join(str(c) for r in rows[:8] for c in r if c)
    if f"{SHEETS[column][:-1].upper()} VOLUME INDICES" not in heads or "2010=100" not in heads:
        raise DosmError(f"The {SHEETS[column]} sheet is not the volume index with 2010=100")
    at = [i for r in rows[:9] for i, c in enumerate(r) if c and "SEASONALLY ADJUSTED" in str(c)]
    at = [i for i in at if i > 0]  # the sheet's title stands in the first column
    if len(set(at)) != 1:
        raise DosmError(f"The {SHEETS[column]} sheet has no single adjusted column")
    out: dict[date, float] = {}
    year = 0
    for row in rows:
        if row[0] is not None and re.fullmatch(r"\d{4}(\.0)?", str(row[0]).strip()):
            year = int(float(str(row[0])))
        month = str(row[2] or "").strip().upper()[:3]
        value = row[at[0]] if len(row) > at[0] else None
        if month not in MONTHS or value is None:
            continue
        if not year or isinstance(value, str) or not isinstance(value, int | float):
            raise DosmError(f"The {SHEETS[column]} sheet has an unreadable row: {row[:9]}")
        period = date(year, MONTHS.index(month) + 1, 1)
        if period in out or (out and period <= max(out)):
            raise DosmError(f"The {SHEETS[column]} sheet is out of order at {period}")
        out[period] = float(value)
    if not out:
        raise DosmError(f"The {SHEETS[column]} sheet has no values")
    return out


def join(table: dict[date, float], newest: dict[date, float]) -> list[tuple[date, float]]:
    """The two files as one series; the months both hold must agree."""
    shared = sorted(set(table) & set(newest))
    if not shared:
        raise DosmError("The two trade index files share no month")
    apart = {p: abs(newest[p] / table[p] - 1) for p in shared}
    worst = max(apart, key=lambda p: apart[p])
    if apart[worst] > REVISED or median(apart.values()) > USUAL:
        raise DosmError(f"The two trade index files differ by {apart[worst]:.1%} in {worst}")
    return sorted((table | newest).items())


class DosmClient(HttpSource):
    source = "dosm"
    min_interval = 15.0
    error = DosmError

    def __init__(self, base_url: str = BASE_URL, today: date | None = None, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 60.0)
        super().__init__(base_url, **kwargs)
        self._client.follow_redirects = True  # the release page redirects to its file
        self._today = today or date.today()
        self._files: tuple[str, bytes] | None = None

    def _newest(self) -> bytes:
        year, month = self._today.year, self._today.month
        for _ in range(MONTHS_BACK):
            params = {"search_year": year, "search_month": month}
            page = self.get(CALENDAR, params, "dosm_calendar.html").text
            for link in dict.fromkeys(RELEASE.findall(page)):
                text = unescape(self.get(PORTAL + link, {}, "dosm_release.html").text)
                if found := FILE.search(text):
                    url, _, document = found[1].partition("?release_document_id=")
                    return self.get(
                        url, {"release_document_id": document}, "dosm_adjusted.xlsx"
                    ).content
            year, month = (year, month - 1) if month > 1 else (year - 1, 12)
        raise DosmError("No release of the last three months has a seasonal adjustment file")

    def series(self, column: str, start: date) -> list[tuple[date, float]]:
        if self._files is None:
            table = self.get(PATH, {}, "tradeidx_sa.csv").content.decode("utf-8-sig")
            self._files = table, self._newest()
        table, book = self._files
        joined = join(parse_table(table, column), parse_workbook(book, column))
        return [(p, v) for p, v in joined if p >= start]
