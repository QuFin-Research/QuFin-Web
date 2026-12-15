"""Bank of England government liability (gilt) nominal spot curve, daily, from its spreadsheets.

The Bank publishes the curves as zip files of .xlsx workbooks at
https://www.bankofengland.co.uk/statistics/yield-curves (read 16 Dec 2026): an archive of the daily
curve since 1979 in eight workbooks, updated at the start of each month, and a small file with the
current month. The Database (IADB) holds only the 5, 10 and 20 year points, so the 2-year point
comes from the sheet "spot, short end" (maturities in months). The archive zip is 39 MB; it supports
HTTP range requests, so only the workbooks that cover the period asked for are fetched.

Terms: the Bank's yield-curve FAQ allows storing the data under the copyright page, which puts
Database reproduction under the Open Government Licence; the spreadsheets carry no licence line of
their own (rule 7: recorded as an open point). The Bank changes its market data provider from the
curve of 18 Dec 2026 (to LSEG and Tullett Prebon, from Bloomberg and Tradeweb): it states the
curves stay broadly comparable (0.5 to 2 basis points on average).
"""

import io
import re
import zipfile
from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError
from app.connectors.xlsx_lite import XlsxError, excel_date, read_rows

BASE_URL = "https://www.bankofengland.co.uk"
_DIR = "/-/media/boe/files/statistics/yield-curves/"
ARCHIVE = _DIR + "glcnominalddata.zip"
LATEST = _DIR + "latest-yield-curve-data.zip"
LATEST_MEMBER = "GLC Nominal daily data current month.xlsx"
_ARCHIVE_MEMBER = re.compile(r"GLC Nominal daily data_(\d{4}) to (\d{4}|present)\.xlsx")
_SHEET = re.compile(r"3\. (nominal )?spot, short end")
BLOCK = 512 * 1024  # bytes per range request


class BoeYieldError(SourceError):
    pass


class _RangeFile(io.RawIOBase):
    """A read-only, seekable view of a remote file, fetched in blocks with range requests."""

    def __init__(self, client: "BoeYieldClient", path: str) -> None:
        self._client, self._path = client, path
        self._pos = 0
        self._blocks: dict[int, bytes] = {}
        probe = client.get(path, {}, None, {"Range": "bytes=-1"})
        match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", probe.headers.get("content-range", ""))
        if match is None:
            raise BoeYieldError("The Bank of England file does not answer range requests")
        self._size = int(match.group(3))

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._pos

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        base = {io.SEEK_SET: 0, io.SEEK_CUR: self._pos, io.SEEK_END: self._size}[whence]
        self._pos = max(0, base + offset)
        return self._pos

    def _fetch(self, start: int, end: int) -> bytes:
        res = self._client.get(self._path, {}, None, {"Range": f"bytes={start}-{end - 1}"})
        return res.content

    def readinto(self, buffer: Any) -> int:
        want = min(len(buffer), self._size - self._pos)
        if want <= 0:
            return 0
        first, last = self._pos // BLOCK, (self._pos + want - 1) // BLOCK
        data = b""
        for n in range(first, last + 1):
            if n not in self._blocks:
                self._blocks[n] = self._fetch(n * BLOCK, min((n + 1) * BLOCK, self._size))
            data += self._blocks[n]
        offset = self._pos - first * BLOCK
        chunk = data[offset : offset + want]
        buffer[: len(chunk)] = chunk
        self._pos += len(chunk)
        return len(chunk)


def spot_column(workbook: bytes, months: int) -> list[tuple[date, float]]:
    """The values of one maturity (in months) from a workbook's "spot, short end" sheet."""
    book = zipfile.ZipFile(io.BytesIO(workbook))
    from app.connectors.xlsx_lite import sheet_names

    sheet = next((s for s in sheet_names(book) if _SHEET.fullmatch(s)), None)
    if sheet is None:
        raise BoeYieldError("The Bank of England workbook has no nominal spot short-end sheet")
    column: int | None = None
    out: list[tuple[date, float]] = []
    for row in read_rows(io.BytesIO(workbook), sheet):
        first = (row[0] if row else None) or ""
        if first.strip().lower() == "months:":
            try:
                column = next(
                    i for i, h in enumerate(row) if i and h and abs(float(h) - months) < 0.01
                )
            except (StopIteration, ValueError):
                raise BoeYieldError(f"The sheet has no {months}-month column") from None
            continue
        if column is None or not first.strip().replace(".", "").isdigit():
            continue
        cell = row[column] if column < len(row) else None
        if cell in (None, ""):
            continue
        try:
            out.append((excel_date(first), float(cell)))
        except (ValueError, XlsxError):
            raise BoeYieldError(f"Unreadable curve row {first!r}") from None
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
        latest = zipfile.ZipFile(io.BytesIO(self.get(LATEST, {}, "glc-latest").content))
        found = dict(spot_column(latest.read(LATEST_MEMBER), months))
        if not found:
            raise BoeYieldError("The Bank of England latest curve file has no values")
        if start < min(found):
            archive = zipfile.ZipFile(_RangeFile(self, ARCHIVE))
            for info in archive.infolist():
                match = _ARCHIVE_MEMBER.fullmatch(info.filename)
                if match is None:
                    continue
                end = 9999 if match.group(2) == "present" else int(match.group(2))
                if end < start.year:
                    continue
                for day, value in spot_column(archive.read(info), months):
                    found.setdefault(day, value)  # the latest file wins an overlap
        return sorted((d, v) for d, v in found.items() if d >= start)
