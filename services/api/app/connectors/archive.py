"""Open an archive a source delivers (a zip of files, a .gz file) and read what is inside.

Everything is read in memory and nothing is written to disk by member name, so a hostile name
(`../x`, an absolute path) cannot escape anywhere; such members are skipped. Size limits stop a
"zip bomb": a member that declares more than `max_member` bytes, or an archive that declares more
than `max_total`, is refused before anything is inflated. A zip inside a zip is opened one level
(`nested`), not endlessly.
"""

import gzip
import io
import re
import zipfile
from collections.abc import Iterator
from typing import IO

from app.connectors.spreadsheet import Table, open_table, sniff

MAX_MEMBER = 512 * 1024 * 1024
MAX_TOTAL = 2 * 1024 * 1024 * 1024
MAX_MEMBERS = 5000
_TABLE_NAME = re.compile(r"\.(xlsx|xlsm|xls|csv|tsv|txt)$", re.IGNORECASE)


class ArchiveError(ValueError):
    pass


def _safe(name: str) -> bool:
    return not (name.startswith(("/", "\\")) or ".." in re.split(r"[\\/]", name) or ":" in name[:3])


class Archive:
    def __init__(
        self,
        source: bytes | IO[bytes] | io.RawIOBase,
        *,
        max_member: int = MAX_MEMBER,
        max_total: int = MAX_TOTAL,
    ) -> None:
        self._max_member = max_member
        try:
            self._zip = zipfile.ZipFile(io.BytesIO(source) if isinstance(source, bytes) else source)
        except zipfile.BadZipFile:
            raise ArchiveError("Not a zip archive") from None
        infos = self._zip.infolist()
        if len(infos) > MAX_MEMBERS:
            raise ArchiveError(f"Archive has {len(infos)} members; the limit is {MAX_MEMBERS}")
        if sum(i.file_size for i in infos) > max_total:
            raise ArchiveError("Archive declares more data than the limit")
        self._infos = {i.filename: i for i in infos if not i.is_dir() and _safe(i.filename)}

    def names(self, pattern: str | None = None) -> list[str]:
        """Member names, optionally only those matching the regular expression (full match)."""
        rx = re.compile(pattern, re.IGNORECASE) if pattern else None
        return [n for n in self._infos if rx is None or rx.fullmatch(n)]

    def read(self, name: str) -> bytes:
        info = self._infos.get(name)
        if info is None:
            raise ArchiveError(f"No member named {name!r}")
        if info.file_size > self._max_member:
            raise ArchiveError(f"Member {name!r} declares {info.file_size} bytes: over the limit")
        with self._zip.open(info) as f:
            data = f.read(self._max_member + 1)  # the declared size can lie: read capped
        if len(data) > self._max_member:
            raise ArchiveError(f"Member {name!r} is larger than it declared")
        return data

    def nested(self, name: str) -> "Archive":
        return Archive(self.read(name), max_member=self._max_member)

    def tables(self, pattern: str | None = None) -> Iterator[tuple[str, Table]]:
        """Each spreadsheet or delimited-text member, in archive order."""
        for name in self.names(pattern):
            if _TABLE_NAME.search(name):
                yield name, open_table(self.read(name))


def read_tables(data: bytes, pattern: str | None = None) -> Iterator[tuple[str, Table]]:
    """The tables in a downloaded file: a zip's members, a gzip's content, or the file itself."""
    if data[:2] == b"\x1f\x8b":
        yield "gzip", open_table(unzip(data))
    elif sniff(data) == "zip":
        yield from Archive(data).tables(pattern)
    else:
        yield "file", open_table(data)


def unzip(data: bytes, limit: int = MAX_MEMBER) -> bytes:
    """The content of a gzip file, refusing one that inflates past `limit`."""
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as f:
        out = f.read(limit + 1)
    if len(out) > limit:
        raise ArchiveError("Compressed file inflates past the limit")
    return out
