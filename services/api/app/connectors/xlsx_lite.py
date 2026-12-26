"""A small reader for .xlsx sheets, from the standard library only (no spreadsheet package).

Reads one named sheet as rows of strings by streaming its XML, so a sheet of a few hundred
thousand cells does not sit in memory as a tree. Numbers come back as the text the file stores
(dates are Excel day serials), empty cells as None. Formulas are not evaluated: the cached value
the file holds is read, which is what the publisher's spreadsheet shows.
"""

import re
import zipfile
from collections.abc import Iterator
from datetime import date, timedelta
from typing import IO
from xml.etree import ElementTree as ET

_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_REF = re.compile(r"([A-Z]+)(\d+)")
EXCEL_EPOCH = date(1899, 12, 30)


class XlsxError(ValueError):
    pass


def parse_xml(data: bytes) -> ET.Element:
    """Parse a small XML part, refusing a DTD: the standard parser expands entities, which a
    hostile file could use to exhaust memory. A real spreadsheet part has no DOCTYPE."""
    if b"<!DOCTYPE" in data[:4096] or b"<!ENTITY" in data[:4096]:
        raise XlsxError("Spreadsheet XML with a DTD is refused")
    return ET.fromstring(data)  # noqa: S314  (DTD refused above)


def _column(ref: str) -> int:
    match = _REF.fullmatch(ref)
    if match is None:
        raise XlsxError(f"Unreadable cell reference {ref!r}")
    n = 0
    for ch in match.group(1):
        n = n * 26 + ord(ch) - 64
    return n - 1


class _Joined:
    """A stream that gives back bytes already read, then carries on with the rest."""

    def __init__(self, head: bytes, rest: IO[bytes]) -> None:
        self._head, self._rest = head, rest

    def read(self, size: int = -1) -> bytes:
        if not self._head:
            return self._rest.read(size)
        if 0 <= size < len(self._head):
            out, self._head = self._head[:size], self._head[size:]
            return out
        out, self._head = self._head, b""
        return out + self._rest.read() if size < 0 else out


def excel_date(serial: str) -> date:
    try:
        return EXCEL_EPOCH + timedelta(days=int(float(serial)))
    except (ValueError, OverflowError):
        raise XlsxError(f"Not an Excel date: {serial!r}") from None


def sheet_names(book: zipfile.ZipFile) -> list[str]:
    root = parse_xml(book.read("xl/workbook.xml"))
    return [s.get("name") or "" for s in root.iter(f"{_NS}sheet")]


def _sheet_path(book: zipfile.ZipFile, name: str) -> str:
    root = parse_xml(book.read("xl/workbook.xml"))
    rid = next(
        (s.get(f"{_REL}id") for s in root.iter(f"{_NS}sheet") if s.get("name") == name), None
    )
    if rid is None:
        raise XlsxError(f"No sheet named {name!r}")
    rels = parse_xml(book.read("xl/_rels/workbook.xml.rels"))
    for rel in rels:
        if rel.get("Id") == rid:
            target = rel.get("Target") or ""
            return target.lstrip("/") if target.startswith("/") else f"xl/{target}"
    raise XlsxError(f"Sheet {name!r} has no part")


def _shared_strings(book: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in book.namelist():
        return []
    root = parse_xml(book.read("xl/sharedStrings.xml"))
    return ["".join(t.text or "" for t in si.iter(f"{_NS}t")) for si in root.iter(f"{_NS}si")]


def read_rows(source: IO[bytes], sheet: str) -> Iterator[list[str | None]]:
    """The sheet's rows in order, each as a list of cell texts indexed by column."""
    try:
        book = zipfile.ZipFile(source)
    except zipfile.BadZipFile:
        raise XlsxError("Not an .xlsx file") from None
    strings = _shared_strings(book)
    with book.open(_sheet_path(book, sheet)) as part:
        head = part.read(4096)
        if b"<!DOCTYPE" in head or b"<!ENTITY" in head:
            raise XlsxError("Spreadsheet XML with a DTD is refused")
        for _event, el in ET.iterparse(  # noqa: S314  (DTD refused above)
            _Joined(head, part), events=("end",)
        ):
            if el.tag != f"{_NS}row":
                continue
            row: list[str | None] = []
            for c in el.iter(f"{_NS}c"):
                col = _column(c.get("r") or "")
                v = c.find(f"{_NS}v")
                text = v.text if v is not None else None
                if text is not None and c.get("t") == "s":
                    text = strings[int(text)]
                row.extend([None] * (col + 1 - len(row)))
                row[col] = text
            yield row
            el.clear()
