"""A reader for old Excel workbooks (.xls, BIFF8 inside an OLE2 file), standard library only.

Same shape as `xlsx_lite`: rows of cell texts for one named sheet. Reads the cached value of each
cell (a formula's last result, as the publisher's file shows it); text, numbers, RK numbers and
shared strings are supported. Dates come back as Excel day serials, as text, like the .xlsx reader
(`xlsx_lite.excel_date` turns them into dates; a 1904-based workbook is refused, not misread).
Older BIFF versions (Excel 5 and earlier) are refused with an error.
"""

import struct
from collections.abc import Iterator
from typing import IO

OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_ENDOFCHAIN, _FREE = 0xFFFFFFFE, 0xFFFFFFFF
_MAX_STREAM = 256 * 1024 * 1024


class XlsError(ValueError):
    pass


def _chain(fat: list[int], start: int) -> Iterator[int]:
    seen = 0
    while start < 0xFFFFFFFA:
        yield start
        start = fat[start]
        seen += 1
        if seen > len(fat) + 1:
            raise XlsError("Corrupt OLE2 sector chain")


def _ole_stream(data: bytes, wanted: tuple[str, ...]) -> bytes:
    if data[:8] != OLE_MAGIC or len(data) < 512:
        raise XlsError("Not an old-format Excel file")
    shift, mini_shift = struct.unpack_from("<HH", data, 0x1E)
    size, mini_size = 1 << shift, 1 << mini_shift
    n_fat, dir_start, _, cutoff, mini_start, n_mini, difat_start, n_difat = struct.unpack_from(
        "<IIIIIIII", data, 0x2C
    )

    def sector(n: int) -> bytes:
        offset = (n + 1) * size
        if offset + size > len(data):
            raise XlsError("Truncated OLE2 file")
        return data[offset : offset + size]

    difat = list(struct.unpack_from("<109I", data, 0x4C))
    nxt = difat_start
    for _ in range(n_difat):
        block = struct.unpack(f"<{size // 4}I", sector(nxt))
        difat += block[:-1]
        nxt = block[-1]
    fat: list[int] = []
    for n in difat[:n_fat]:
        fat += struct.unpack(f"<{size // 4}I", sector(n))
    directory = b"".join(sector(n) for n in _chain(fat, dir_start))
    entries = []
    for i in range(0, len(directory) - 127, 128):
        raw = directory[i : i + 128]
        name_len = struct.unpack_from("<H", raw, 64)[0]
        name = raw[: max(name_len - 2, 0)].decode("utf-16le", "replace")
        kind = raw[66]
        start, length = struct.unpack_from("<IQ", raw, 116)
        entries.append((name, kind, start, length))
    root = next((e for e in entries if e[1] == 5), None)
    entry = next((e for e in entries if e[1] == 2 and e[0] in wanted), None)
    if entry is None or root is None:
        raise XlsError("The file has no Workbook stream")
    _, _, start, length = entry
    if length > _MAX_STREAM:
        raise XlsError("Workbook stream is too large")
    if length >= cutoff:
        return b"".join(sector(n) for n in _chain(fat, start))[:length]
    mini_fat: list[int] = []
    for n in _chain(fat, mini_start) if n_mini else ():
        mini_fat += struct.unpack(f"<{size // 4}I", sector(n))
    container = b"".join(sector(n) for n in _chain(fat, root[2]))
    out = b""
    for n in _chain(mini_fat, start):
        out += container[n * mini_size : (n + 1) * mini_size]
    return out[:length]


class _Chunks:
    """A record body split at CONTINUE boundaries, read as one stream where a string that spans
    a boundary repeats its encoding flag byte at the start of the next chunk."""

    def __init__(self, chunks: list[bytes]) -> None:
        self.chunks, self.i, self.pos = chunks, 0, 0

    def _roll(self) -> None:
        while self.i < len(self.chunks) and self.pos >= len(self.chunks[self.i]):
            self.i, self.pos = self.i + 1, 0

    def more(self) -> bool:
        self._roll()
        return self.i < len(self.chunks)

    def take(self, n: int) -> bytes:
        out = b""
        while n > 0:
            self._roll()
            if self.i >= len(self.chunks):
                raise XlsError("Shared string table ends early")
            piece = self.chunks[self.i][self.pos : self.pos + n]
            self.pos += len(piece)
            n -= len(piece)
            out += piece
        return out

    def string(self, chars: int, wide: bool) -> str:
        out: list[str] = []
        while chars > 0:
            self._roll()
            if self.i >= len(self.chunks):
                raise XlsError("Shared string table ends early")
            if self.pos == 0 and out:  # a continued string starts again with a flag byte
                wide = bool(self.chunks[self.i][0] & 1)
                self.pos = 1
            width = 2 if wide else 1
            n = min(chars, (len(self.chunks[self.i]) - self.pos) // width)
            raw = self.chunks[self.i][self.pos : self.pos + n * width]
            self.pos += n * width
            out.append(raw.decode("utf-16le" if wide else "latin-1"))
            chars -= n
            if n == 0 and self.pos >= len(self.chunks[self.i]):
                self._roll()
        return "".join(out)


def _unicode_string(cur: _Chunks, chars: int) -> str:
    flags = cur.take(1)[0]
    runs = struct.unpack("<H", cur.take(2))[0] if flags & 8 else 0
    ext = struct.unpack("<I", cur.take(4))[0] if flags & 4 else 0
    text = cur.string(chars, bool(flags & 1))
    cur.take(4 * runs + ext)
    return text


def _records(data: bytes, pos: int = 0) -> Iterator[tuple[int, bytes, list[bytes]]]:
    """(id, body, parts) with CONTINUE records (0x3C) folded into the record before them."""
    while pos + 4 <= len(data):
        rid, length = struct.unpack_from("<HH", data, pos)
        body = [data[pos + 4 : pos + 4 + length]]
        pos += 4 + length
        while pos + 4 <= len(data) and struct.unpack_from("<H", data, pos)[0] == 0x3C:
            n = struct.unpack_from("<H", data, pos + 2)[0]
            body.append(data[pos + 4 : pos + 4 + n])
            pos += 4 + n
        yield rid, body[0], body


def _rk(value: int) -> float:
    if value & 2:
        number = float(struct.unpack("<i", struct.pack("<I", value))[0] >> 2)
    else:
        number = struct.unpack("<d", struct.pack("<Q", (value & 0xFFFFFFFC) << 32))[0]
    return number / 100 if value & 1 else number


def _text(number: float) -> str:
    return str(int(number)) if number == int(number) and abs(number) < 1e15 else repr(number)


def _globals(stream: bytes) -> tuple[list[tuple[str, int]], list[str]]:
    sheets: list[tuple[str, int]] = []
    strings: list[str] = []
    for rid, body, parts in _records(stream):
        if rid == 0x0022 and struct.unpack_from("<H", body)[0] == 1:
            raise XlsError("A 1904-based workbook is not supported")
        if rid == 0x0085:
            offset = struct.unpack_from("<I", body)[0]
            chars, flags = body[6], body[7]
            name = body[8 : 8 + chars * (2 if flags & 1 else 1)]
            sheets.append((name.decode("utf-16le" if flags & 1 else "latin-1"), offset))
        elif rid == 0x00FC:
            cur = _Chunks(parts)
            cur.take(8)
            count = struct.unpack("<I", body[4:8])[0]
            for _ in range(count):
                if not cur.more():
                    break
                chars = struct.unpack("<H", cur.take(2))[0]
                strings.append(_unicode_string(cur, chars))
        elif rid == 0x000A:
            break
    return sheets, strings


def sheet_names(source: IO[bytes]) -> list[str]:
    return [name for name, _ in _globals(_ole_stream(source.read(), ("Workbook", "Book")))[0]]


def read_rows(source: IO[bytes], sheet: str) -> Iterator[list[str | None]]:
    stream = _ole_stream(source.read(), ("Workbook", "Book"))
    sheets, strings = _globals(stream)
    offset = next((o for n, o in sheets if n == sheet), None)
    if offset is None:
        raise XlsError(f"No sheet named {sheet!r}")
    cells: dict[int, dict[int, str]] = {}
    pending: tuple[int, int] | None = None  # a formula whose text result follows
    depth = 0
    for rid, body, _parts in _records(stream, offset):
        if rid == 0x0809:
            depth += 1
            continue
        if rid == 0x000A:
            depth -= 1
            if depth <= 0:
                break
            continue
        if depth != 1:
            continue
        if rid == 0x00FD:
            r, c, _xf, idx = struct.unpack_from("<HHHI", body)
            cells.setdefault(r, {})[c] = strings[idx]
        elif rid == 0x0203:
            r, c, _xf, v = struct.unpack_from("<HHHd", body)
            cells.setdefault(r, {})[c] = _text(v)
        elif rid == 0x027E:
            r, c, _xf, v = struct.unpack_from("<HHHI", body)
            cells.setdefault(r, {})[c] = _text(_rk(v))
        elif rid == 0x00BD:
            r, first = struct.unpack_from("<HH", body)
            last = struct.unpack_from("<H", body, len(body) - 2)[0]
            for k in range(last - first + 1):
                v = struct.unpack_from("<I", body, 4 + 6 * k + 2)[0]
                cells.setdefault(r, {})[first + k] = _text(_rk(v))
        elif rid == 0x0204:
            r, c, _xf, n = struct.unpack_from("<HHHH", body)
            flags = body[10]
            cells.setdefault(r, {})[c] = body[11 : 11 + n * (2 if flags & 1 else 1)].decode(
                "utf-16le" if flags & 1 else "latin-1"
            )
        elif rid == 0x0006:
            r, c = struct.unpack_from("<HH", body)
            if body[12:14] == b"\xff\xff" and body[6] == 0:
                pending = (r, c)  # the string follows in a STRING record
            elif body[12:14] != b"\xff\xff":
                cells.setdefault(r, {})[c] = _text(struct.unpack_from("<d", body, 6)[0])
        elif rid == 0x0207 and pending is not None:
            n = struct.unpack_from("<H", body)[0]
            cells.setdefault(pending[0], {})[pending[1]] = _unicode_string(_Chunks([body[2:]]), n)
            pending = None
    for r in sorted(cells):
        width = max(cells[r]) + 1
        yield [cells[r].get(c) for c in range(width)]
