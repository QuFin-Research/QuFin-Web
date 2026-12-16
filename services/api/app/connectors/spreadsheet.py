"""One way to read a tabular file a source hands over, whatever its format.

`open_table(data, name)` looks at the bytes, not the file name, and returns a `Table` with the
same calls for every format: the sheets (a CSV has one), and the rows of a sheet as lists of cell
texts. Supported: .xlsx / .xlsm (`xlsx_lite`), .xls (`xls_lite`, Excel 97-2003), CSV and TSV.
Archives are handled one level up by `archive.read_tables`.

Cells are text: numbers as stored, dates as Excel day serials (`excel_date`), empty cells None.
"""

import csv
import io
import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date

from app.connectors import xls_lite, xlsx_lite
from app.connectors.xls_lite import XlsError
from app.connectors.xlsx_lite import XlsxError, excel_date

__all__ = ["Table", "TableError", "excel_date", "open_table", "sniff"]


class TableError(ValueError):
    pass


def sniff(data: bytes) -> str:
    """ "xlsx", "xls", "csv" or "zip" from the first bytes."""
    if data[:8] == xls_lite.OLE_MAGIC:
        return "xls"
    if data[:4] == b"PK\x03\x04":
        return "xlsx" if b"xl/workbook.xml" in data[:65536] or _is_workbook(data) else "zip"
    head = data[:4096]
    if (
        head.lstrip(b"\xef\xbb\xbf \r\n\t")[:15]
        .lower()
        .startswith((b"<!doctype", b"<html", b"<?xml"))
    ):
        raise TableError("A web page or XML, not a table (an error page?)")
    if b"\x00" in head:
        raise TableError("Not a recognised table format")
    return "csv"


def _is_workbook(data: bytes) -> bool:
    import zipfile

    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            return "xl/workbook.xml" in z.namelist()
    except zipfile.BadZipFile:
        return False


@dataclass(frozen=True)
class Table:
    kind: str
    data: bytes

    def sheets(self) -> list[str]:
        try:
            if self.kind == "xlsx":
                import zipfile

                return xlsx_lite.sheet_names(zipfile.ZipFile(io.BytesIO(self.data)))
            if self.kind == "xls":
                return xls_lite.sheet_names(io.BytesIO(self.data))
        except (XlsxError, XlsError) as exc:
            raise TableError(str(exc)) from None
        return ["csv"]

    def find_sheet(self, pattern: str) -> str:
        """The one sheet whose name matches the regular expression (case-insensitive)."""
        found = [s for s in self.sheets() if re.fullmatch(pattern, s, re.IGNORECASE)]
        if len(found) != 1:
            raise TableError(f"Expected one sheet matching {pattern!r}, found {found}")
        return found[0]

    def rows(self, sheet: str | None = None) -> Iterator[list[str | None]]:
        name = sheet or self.sheets()[0]
        try:
            if self.kind == "xlsx":
                yield from xlsx_lite.read_rows(io.BytesIO(self.data), name)
            elif self.kind == "xls":
                yield from xls_lite.read_rows(io.BytesIO(self.data), name)
            else:
                text = self.data.decode("utf-8-sig", errors="replace")
                dialect = csv.excel_tab if text.count("\t") > text.count(",") else csv.excel
                for row in csv.reader(io.StringIO(text), dialect):
                    yield [c if c != "" else None for c in row]
        except (XlsxError, XlsError) as exc:
            raise TableError(str(exc)) from None


def open_table(data: bytes) -> Table:
    kind = sniff(data)
    if kind == "zip":
        raise TableError("An archive, not a table: open it with archive.read_tables")
    return Table(kind, data)


def serial_to_date(text: str) -> date:
    try:
        return excel_date(text)
    except XlsxError as exc:
        raise TableError(str(exc)) from None
