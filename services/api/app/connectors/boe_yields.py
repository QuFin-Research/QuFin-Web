"""Bank of England government liability (gilt) nominal spot curve, daily, from its spreadsheets.

The Bank publishes the curves as zip files of .xlsx workbooks at
https://www.bankofengland.co.uk/statistics/yield-curves (read 16 Dec 2026): an archive of the daily
curve since 1979 in eight workbooks, updated at the start of each month, and a small file with the
current month. The Database (IADB) holds only the 5, 10 and 20 year points, so the 2-year point
comes from the sheet "spot, short end" (maturities in months) and longer ones from the sheet "spot
curve" (maturities in years). The archive zip is 39 MB; it supports
HTTP range requests, so only the workbooks that cover the period asked for are fetched.

Terms: the Bank's yield-curve FAQ allows storing the data under the copyright page, which puts
Database reproduction under the Open Government Licence; the spreadsheets carry no licence line of
their own (rule 7: recorded as an open point). The Bank changes its market data provider from the
curve of 18 Dec 2026 (to LSEG and Tullett Prebon, from Bloomberg and Tradeweb): it states the
curves stay broadly comparable (0.5 to 2 basis points on average).
"""

import re
from datetime import date
from typing import Any

from app.connectors.archive import Archive, ArchiveError
from app.connectors.base import HttpSource, SourceError
from app.connectors.remote_file import RangeFile
from app.connectors.spreadsheet import TableError, open_table, serial_to_date

BASE_URL = "https://www.bankofengland.co.uk"
_DIR = "/-/media/boe/files/statistics/yield-curves/"
ARCHIVE = _DIR + "glcnominalddata.zip"
LATEST = _DIR + "latest-yield-curve-data.zip"
LATEST_MEMBER = "GLC Nominal daily data current month.xlsx"
_ARCHIVE_MEMBER = re.compile(r"GLC Nominal daily data_(\d{4}) to (\d{4}|present)\.xlsx")
# A maturity up to five years is on the short-end sheet, in months; a longer one on the full curve,
# in years.
SHORT_END_MONTHS = 60
_SHORT = (r"3\. (nominal )?spot, short end", "months:", 1)
_LONG = (r"4\. (nominal )?spot curve", "years:", 12)


class BoeYieldError(SourceError):
    pass


def spot_column(workbook: bytes, months: int) -> list[tuple[date, float]]:
    """The values of one maturity (in months) from the workbook's sheet that holds it."""
    pattern, header, scale = _SHORT if months <= SHORT_END_MONTHS else _LONG
    try:
        table = open_table(workbook)
        sheet = table.find_sheet(pattern)
    except TableError as exc:
        raise BoeYieldError(
            f"The Bank of England workbook has no usable curve sheet: {exc}"
        ) from None
    column: int | None = None
    out: list[tuple[date, float]] = []
    try:
        for row in table.rows(sheet):
            first = (row[0] if row else None) or ""
            if first.strip().lower() == header:
                try:
                    column = next(
                        i
                        for i, h in enumerate(row)
                        if i and h and abs(float(h) * scale - months) < 0.01
                    )
                except (StopIteration, ValueError):
                    raise BoeYieldError(f"The sheet has no {months}-month column") from None
                continue
            if column is None or not first.strip().replace(".", "").isdigit():
                continue
            cell = row[column] if column < len(row) else None
            if cell in (None, ""):
                continue
            out.append((serial_to_date(first), float(cell)))
    except (TableError, ValueError):
        raise BoeYieldError("Unreadable row in the Bank of England curve sheet") from None
    return out


class BoeYieldClient(HttpSource):
    source = "boe"
    min_interval = 2.0  # rule 28: no stated limit; a few range requests, two seconds apart
    error = BoeYieldError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 180.0)
        super().__init__(base_url, **kwargs)

    def nominal_spot(self, months: int, start: date) -> list[tuple[date, float]]:
        """The nominal spot yield at `months` maturity for each curve date from `start`.

        The current month comes from the small latest file; earlier months from the archive
        workbooks that cover `start` onward (all of them for a full history).
        """
        try:
            latest = Archive(self.get(LATEST, {}, "glc-latest").content)
            found = dict(spot_column(latest.read(LATEST_MEMBER), months))
        except ArchiveError as exc:
            raise BoeYieldError(str(exc)) from None
        if not found:
            raise BoeYieldError("The Bank of England latest curve file has no values")
        if start < min(found):
            try:
                archive = Archive(RangeFile(self, ARCHIVE, BoeYieldError))
                for name in archive.names():
                    match = _ARCHIVE_MEMBER.fullmatch(name)
                    if match is None:
                        continue
                    end = 9999 if match.group(2) == "present" else int(match.group(2))
                    if end < start.year:
                        continue
                    for day, value in spot_column(archive.read(name), months):
                        found.setdefault(day, value)  # the latest file wins an overlap
            except ArchiveError as exc:
                raise BoeYieldError(str(exc)) from None
        return sorted((d, v) for d, v in found.items() if d >= start)
