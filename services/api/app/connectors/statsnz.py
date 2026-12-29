"""Stats NZ's release files (keyless CSV, whole history in each).

https://www.stats.govt.nz/large-datasets/csv-files-for-download/ links the newest file of every
release. The path changes with each release, so the page is read first and the newest file whose
name starts with the release's stem is taken. A file is a CSV, or a ZIP holding one or more. Every
file has the columns Series_reference, Period and Data_value (read 24 Dec 2026). Period is
`2026.09`: the month, or the last month of a quarter, stored here as the quarter's first month.
October may lose its zero (`2026.1`); January is always `.01`.

Terms: Creative Commons Attribution 4.0 (www.stats.govt.nz/about-us/copyright/, read 24 Dec 2026).
robots.txt asks for 10 seconds between requests, which `min_interval` keeps (rule 28). A file is
read once per run, however many series it holds.
"""

import csv
import html
import io
import re
import zipfile
from collections.abc import Iterable
from datetime import date
from typing import Any, Literal

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://www.stats.govt.nz"
INDEX = "/large-datasets/csv-files-for-download/"
_LINK = re.compile(r"/assets/(?:Uploads|Experimental)/[^\"\s\\<>]+\.(?:csv|zip)")
_MONTHS = (
    "january", "february", "march", "april", "may", "june", "july", "august", "september",
    "october", "november", "december",
)  # fmt: skip
_WHEN = rf"-({'|'.join(_MONTHS)})-(\d{{4}})(?:-quarter)?"
_PERIOD = re.compile(r"^(\d{4})\.(\d{1,2})$")
_EMPTY = frozenset({"", "NA", "..", "C", "S"})
Frequency = Literal["Monthly", "Quarterly"]


class StatsNzError(SourceError):
    pass


def parse_period(text: str, frequency: Frequency) -> date:
    match = _PERIOD.match(text.strip())
    if not match:
        raise StatsNzError(f"Unsupported Stats NZ period {text!r}")
    month = 10 if match[2] == "1" else int(match[2])
    if not 1 <= month <= 12 or (frequency == "Quarterly" and month % 3):
        raise StatsNzError(f"Period {text!r} is not {frequency.lower()}")
    return date(int(match[1]), month - 2 if frequency == "Quarterly" else month, 1)


def newest_file(page: str, stem: str) -> str:
    """The path of the newest release file named `<stem>-<month>-<year>`. A `-*-` in the stem
    marks where the date stands in the names that carry more text after it. A release may be named
    provisional (overseas trade indexes); the final file of the same period is preferred."""
    before, _, after = stem.partition("-*-")
    tail = f"-{re.escape(after)}" if after else ""
    named = re.compile(rf"^{re.escape(before)}{_WHEN}{tail}(-provisional)?\.(?:csv|zip)$")
    found = []
    for path in set(_LINK.findall(html.unescape(page).replace("\\/", "/"))):
        name = path.rsplit("/", 1)[-1].lower()
        release = named.match(name)
        if release:
            final = release[3] is None
            found.append((int(release[2]), _MONTHS.index(release[1]), final, path))
    if not found:
        raise StatsNzError(f"Stats NZ's download page lists no file for {stem}")
    return max(found)[3]


def read_series(lines: Iterable[str], wanted: frozenset[str]) -> dict[str, dict[str, str]]:
    """Reference -> period -> value, as printed, for the wanted references of one CSV."""
    rows = csv.reader(lines)
    header = [c.strip().lower() for c in next(rows, [])]
    try:
        ref, period = header.index("series_reference"), header.index("period")
        value = header.index("data_value" if "data_value" in header else "value")
    except ValueError:
        raise StatsNzError("a Stats NZ file no longer has its three known columns") from None
    out: dict[str, dict[str, str]] = {}
    for row in rows:
        if len(row) > value and row[ref] in wanted and row[value].strip() not in _EMPTY:
            out.setdefault(row[ref], {})[row[period]] = row[value].strip()
    return out


class StatsNzClient(HttpSource):
    source = "statsnz"
    min_interval = 10.0  # robots.txt: Crawl-delay 10
    error = StatsNzError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 90.0)
        super().__init__(base_url, **kwargs)
        self._page: str | None = None
        self._files: dict[str, bytes] = {}

    def _file(self, stem: str) -> bytes:
        if stem not in self._files:
            if self._page is None:
                self._page = self.get(INDEX, {}).text
            path = newest_file(self._page, stem)
            self._files[stem] = self.get(path, {}, path.rsplit("/", 1)[-1]).content
        return self._files[stem]

    def series(
        self,
        stem: str,
        reference: str,
        frequency: Frequency,
        start: date | None = None,
        member: str = "",
    ) -> list[tuple[date, float]]:
        """One series, oldest first. `member` is text in the name of the CSV inside a ZIP."""
        body = self._file(stem)
        wanted = frozenset({reference})
        if zipfile.is_zipfile(io.BytesIO(body)):
            with zipfile.ZipFile(io.BytesIO(body)) as archive:
                names = [n for n in archive.namelist() if n.endswith(".csv") and member in n]
                if len(names) != 1:
                    raise StatsNzError(f"{stem}: expected one CSV like {member!r}, got {names}")
                with archive.open(names[0]) as raw:
                    text = io.TextIOWrapper(raw, "utf-8-sig", errors="replace", newline="")
                    found = read_series(text, wanted)
        else:
            text = io.TextIOWrapper(io.BytesIO(body), "utf-8-sig", errors="replace", newline="")
            found = read_series(text, wanted)
        if reference not in found:
            raise StatsNzError(f"{stem} has no values for {reference}")
        out = []
        for period, value in found[reference].items():
            when = parse_period(period, frequency)
            if start is not None and when < start:
                continue
            try:
                out.append((when, float(value)))
            except ValueError:
                raise StatsNzError(f"{reference}: bad value {value!r}") from None
        return sorted(out)
