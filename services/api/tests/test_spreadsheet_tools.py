"""Reading sources' files: .xlsx, .xls, CSV, zip and gzip containers, and the safety limits."""

import gzip
import io
import struct
import zipfile
from datetime import date

import pytest

from app.connectors import archive as arc
from app.connectors.archive import Archive, ArchiveError, read_tables
from app.connectors.spreadsheet import TableError, open_table, serial_to_date, sniff
from app.connectors.xls_lite import XlsError
from tests.test_boe_yields import workbook


def _rec(rid: int, body: bytes) -> bytes:
    return struct.pack("<HH", rid, len(body)) + body


def _ole(stream: bytes) -> bytes:
    """A one-stream OLE2 file, 512-byte sectors, the stream padded past the mini-stream cutoff."""
    stream = stream.ljust(max(len(stream), 4096), b"\x00")
    n = -(-len(stream) // 512)
    fat = [0xFFFFFFFD, 0xFFFFFFFE] + [i + 3 for i in range(n - 1)] + [0xFFFFFFFE]
    fat_sector = struct.pack("<128I", *(fat + [0xFFFFFFFF] * (128 - len(fat))))

    def entry(name: str, kind: int, child: int, start: int, size: int) -> bytes:
        raw = name.encode("utf-16le").ljust(64, b"\x00")
        return (
            raw
            + struct.pack("<HBB", len(name) * 2 + 2, kind, 1)
            + struct.pack("<III", 0xFFFFFFFF, 0xFFFFFFFF, child)
            + b"\x00" * 36
            + struct.pack("<IQ", start, size)
        )

    directory = (
        entry("Root Entry", 5, 1, 0xFFFFFFFE, 0) + entry("Workbook", 2, 0xFFFFFFFF, 2, len(stream))
    ).ljust(512, b"\x00")
    header = (
        b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
        + b"\x00" * 16
        + struct.pack("<HHHHH", 0x3E, 3, 0xFFFE, 9, 6)
        + b"\x00" * 6
        + struct.pack("<IIIIIIIII", 0, 1, 1, 0, 4096, 0xFFFFFFFE, 0, 0xFFFFFFFE, 0)
        + struct.pack("<109I", 0, *([0xFFFFFFFF] * 108))
    )
    return header + fat_sector + directory + stream.ljust(n * 512, b"\x00")


def xls(rows_sheet: list[bytes], names=("Data",)) -> bytes:
    bof = lambda kind: _rec(0x0809, struct.pack("<HHHH", 0x0600, kind, 0, 0) + b"\x00" * 8)  # noqa: E731
    # "Hello World" is split across a CONTINUE record; the second part restates its flag byte
    sst_head = struct.pack("<II", 2, 2) + struct.pack("<HB", 11, 0) + b"Hello"
    sst = _rec(0x00FC, sst_head) + _rec(0x003C, b"\x00" + b" World")
    second = struct.pack("<HB", 3, 1) + "é€x".encode("utf-16le")  # a wide (UTF-16) string
    sst = _rec(0x00FC, sst_head) + _rec(0x003C, b"\x00 World" + second)
    pad = _rec(0x1234, b"\x00" * 3000)
    eof = _rec(0x000A, b"")
    bound_len = sum(len(_rec(0x0085, b"\x00" * 8 + n.encode())) for n in names)
    globals_ = bof(0x0005) + sst + pad
    sheet_at = len(globals_) + bound_len + len(eof)
    bounds = b"".join(
        _rec(0x0085, struct.pack("<IBBBB", sheet_at, 0, 0, len(n), 0) + n.encode()) for n in names
    )
    return _ole(globals_ + bounds + eof + bof(0x0010) + b"".join(rows_sheet) + eof)


def rk(row, col, value: int):  # an integer RK (bit 1 set), shifted left two
    return _rec(0x027E, struct.pack("<HHHI", row, col, 0, (value << 2 | 2) & 0xFFFFFFFF))


SHEET = [
    _rec(0x00FD, struct.pack("<HHHI", 0, 0, 0, 0)),  # "Hello World"
    _rec(0x00FD, struct.pack("<HHHI", 0, 1, 0, 1)),  # the wide string
    _rec(0x0203, struct.pack("<HHHd", 1, 0, 0, 4.55)),  # a number
    rk(1, 1, 46357),  # an RK integer
    rk(2, 0, -5),  # a negative RK
    _rec(0x027E, struct.pack("<HHHI", 2, 1, 0, (1234 << 2) | 3)),  # RK integer/100: 12.34
    _rec(
        0x00BD,
        struct.pack("<HH", 3, 0)
        + struct.pack("<HI", 0, (7 << 2) | 2)
        + struct.pack("<HI", 0, (8 << 2) | 2)
        + struct.pack("<H", 1),
    ),
    _rec(0x0006, struct.pack("<HHH", 4, 0, 0) + struct.pack("<d", 2.5) + b"\x00" * 6),  # formula
]


def test_an_old_excel_file_gives_its_strings_numbers_rk_and_formula_values():
    table = open_table(xls(SHEET))
    assert table.kind == "xls" and table.sheets() == ["Data"]
    rows = list(table.rows("Data"))
    assert rows[0] == ["Hello World", "é€x"]  # a string split by CONTINUE; a UTF-16 string
    assert rows[1] == ["4.55", "46357"]
    assert rows[2] == ["-5", "12.34"]
    assert rows[3] == ["7", "8"]  # MULRK
    assert rows[4] == ["2.5"]
    assert serial_to_date("46357") == date(2026, 12, 1)


def test_the_format_is_found_from_the_bytes_not_the_name():
    assert sniff(xls(SHEET)) == "xls"
    assert sniff(workbook([["a", 1]])) == "xlsx"
    assert sniff(b"a,b\n1,2\n") == "csv"
    with pytest.raises(TableError):
        sniff(b"\x00\x01\x02binary")


def test_a_corrupt_old_file_is_a_table_error_not_a_crash():
    bad = bytearray(xls(SHEET))
    with pytest.raises(TableError):
        list(open_table(bytes(bad[:600])).rows("Data"))
    with pytest.raises(XlsError):
        from app.connectors.xls_lite import read_rows

        list(read_rows(io.BytesIO(bytes(bad)), "Missing"))


def test_csv_and_tab_separated_text_read_like_a_sheet():
    assert list(open_table(b"\xef\xbb\xbfa,b\n1,\n").rows()) == [["a", "b"], ["1", None]]
    assert list(open_table(b"a\tb\n1\t2\n").rows()) == [["a", "b"], ["1", "2"]]


def zip_of(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


def test_a_zip_gives_every_table_whatever_its_format_and_skips_the_rest():
    data = zip_of(
        {
            "a.xlsx": workbook([["x", "y"]]),
            "dir/b.xls": xls(SHEET),
            "c.csv": b"p,q\n1,2\n",
            "readme.pdf": b"%PDF",
        }
    )
    got = {name: t.kind for name, t in read_tables(data)}
    assert got == {"a.xlsx": "xlsx", "dir/b.xls": "xls", "c.csv": "csv"}
    assert Archive(data).names(r".*\.xlsx") == ["a.xlsx"]


def test_a_gzip_file_and_a_plain_file_are_read_too():
    assert [(n, t.kind) for n, t in read_tables(gzip.compress(b"a,b\n1,2\n"))] == [("gzip", "csv")]
    assert [(n, t.kind) for n, t in read_tables(b"a,b\n")] == [("file", "csv")]


def test_unsafe_names_and_oversize_members_are_refused():
    data = zip_of({"../evil.csv": b"a\n", "/abs.csv": b"a\n", "ok.csv": b"a\n" * 10})
    assert Archive(data).names() == ["ok.csv"]
    with pytest.raises(ArchiveError):
        Archive(data, max_member=5).read("ok.csv")
    with pytest.raises(ArchiveError):
        Archive(data, max_total=5)
    with pytest.raises(ArchiveError):
        arc.unzip(gzip.compress(b"x" * 1000), limit=10)
    with pytest.raises(ArchiveError):
        Archive(b"not a zip")


def test_a_zip_inside_a_zip_opens_one_level():
    outer = zip_of({"in.zip": zip_of({"t.csv": b"a,b\n"})})
    assert Archive(outer).nested("in.zip").names() == ["t.csv"]


def test_an_html_error_page_is_refused_not_read_as_csv():
    with pytest.raises(TableError):
        open_table(b"<!DOCTYPE html>\n<html><body>404 Not Found</body></html>")
