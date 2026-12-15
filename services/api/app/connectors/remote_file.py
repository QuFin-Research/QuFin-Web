"""A remote file read in blocks with HTTP range requests, so a large zip (tens of megabytes) can be
opened and only the members wanted are fetched. Needs a server that answers `Range` (the source's
`HttpSource.get` is used, so its request spacing, refusal stop and raw-zone copy all apply)."""

import io
import re
from typing import Any

from app.connectors.base import SourceError

BLOCK = 512 * 1024  # bytes per range request


class RangeFile(io.RawIOBase):
    """A read-only, seekable view of a remote file, fetched in blocks with range requests."""

    def __init__(self, client: Any, path: str, error: type[SourceError] = SourceError) -> None:
        self._client, self._path = client, path
        self._pos = 0
        self._blocks: dict[int, bytes] = {}
        probe = client.get(path, {}, None, {"Range": "bytes=-1"})
        match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", probe.headers.get("content-range", ""))
        if match is None:
            raise error("The Bank of England file does not answer range requests")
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
