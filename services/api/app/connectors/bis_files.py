"""The BIS's official download files, for when its API is down: https://data.bis.org

The portal offers every dataset as a zipped CSV at `/static/bulk/<flow>_csv_flat.zip`; its
robots.txt allows the path (read 24 Dec 2026). On that day the API answered 503, "Application is
not available", to every request while the files, dated 22 Dec 2026, were served. They hold the same
series under the same codes. The API stays the normal route: a file is large (the debt securities
are 64 MB, 3.6 GB unpacked). `BisOutageClient` turns to the files only when the API is down, never
when it refuses us (rule 28); `ingest-bis --files` reads them without asking the API.

`many` answers a key as `BisClient.many` does, so units, completeness and the load gate are checked
the same way. Every coded cell reads `CODE: Label`; the header separates names by a comma with no
space after it, as some labels hold commas.
"""

import csv
import io
import re
import tempfile
import zipfile
from collections.abc import Iterator
from datetime import date, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import IO, Any

from app.connectors.bis import DATAFLOW_VERSION, BisClient
from app.connectors.sdmx import SdmxError, SdmxSeries, _check_identifier, parse_period

FILES_URL = "https://data.bis.org"
AREA_DIMENSIONS = frozenset({"REF_AREA", "BORROWERS_CTY", "ISSUER_RES"})
_CHUNK = 1 << 25
# The service is down or unreachable. A 403 or 429 is a refusal, which the files must not get round.
OUTAGE = re.compile(r"returned 5\d\d\b|request failed|kept failing")


def _code(cell: str) -> str:
    return cell.split(": ", 1)[0]


def _label(cell: str) -> str:
    return cell.split(": ", 1)[-1]


def _lines_with(source: IO[bytes], pattern: re.Pattern[bytes]) -> Iterator[bytes]:
    """Whole lines that hold the pattern. Searching blocks is far faster than reading each line."""
    tail = b""
    while block := source.read(_CHUNK):
        block = tail + block
        end = block.rfind(b"\n") + 1
        tail, block = block[end:], block[:end]
        done = 0
        for match in pattern.finditer(block):
            if match.start() < done:
                continue
            first = block.rfind(b"\n", 0, match.start()) + 1
            done = block.find(b"\n", match.start())
            yield block[first:done]
    if pattern.search(tail):
        yield tail


def read_file(source: IO[bytes], flow: str, key: str, start: date | None) -> list[SdmxSeries]:
    """The series a key selects. Parts may be joined with "+" and "*" takes any value."""
    header = re.split(r",(?=\S)", source.readline().decode("utf-8-sig").strip())
    names = [h.split(":", 1)[0] for h in header]
    try:
        first, period_at, value_at = (
            names.index("FREQ"),
            names.index("TIME_PERIOD"),
            names.index("OBS_VALUE"),
        )
    except ValueError:
        raise SdmxError(f"{flow}: the BIS file no longer has its known columns") from None
    dimensions = names[first:period_at]
    wanted = [None if p == "*" else frozenset(p.split("+")) for p in key.split(".")]
    if len(wanted) != len(dimensions):
        raise SdmxError(f"{flow}/{key}: the file has {len(dimensions)} dimensions")
    areas = next(
        (w for d, w in zip(dimensions, wanted, strict=True) if d in AREA_DIMENSIONS and w), None
    )
    if not areas:
        raise SdmxError(f"{flow}/{key}: name the economies")
    pattern = re.compile(b",(?:" + "|".join(sorted(areas)).encode() + b"): ")
    # A cell every wanted row holds, checked before the row is parsed: most rows fail here.
    needed = [b"," + next(iter(w)).encode() + b": " for w in wanted if w and len(w) == 1]
    found: dict[str, tuple[dict[str, str], dict[str, str], dict[date, float | None]]] = {}
    for line in _lines_with(source, pattern):
        if any(cell not in line for cell in needed):
            continue
        row = next(csv.reader(io.StringIO(line.decode("utf-8"))))
        codes = [_code(c) for c in row[first:period_at]]
        if any(w is not None and c not in w for c, w in zip(codes, wanted, strict=False)):
            continue
        if len(row) != len(names):
            raise SdmxError(f"{flow}/{key}: a row has {len(row)} cells, not {len(names)}")
        period = parse_period(row[period_at])
        if start is not None and period < start:
            continue
        own = ".".join(codes)
        if own not in found:
            # Every column the API calls an attribute, by its label ("Billions", "Per cent").
            stated = {n: _label(c) for n, c in zip(names, row, strict=True) if c}
            attributes = {n: c for n, c in stated.items() if n not in dimensions}
            found[own] = (dict(zip(dimensions, codes, strict=True)), attributes, {})
        text = row[value_at]
        found[own][2][period] = None if text in {"", "NaN"} else float(text)
    return [
        SdmxSeries(flow, own, attributes.get("TITLE", own), attributes, sorted(obs.items()), dims)
        for own, (dims, attributes, obs) in found.items()
    ]


class BisFileClient(BisClient):
    """Answers like the API from the download files. A file is fetched once per run."""

    def __init__(self, base_url: str = FILES_URL, **kwargs: Any) -> None:
        kwargs.setdefault("headers", {})
        kwargs.setdefault("timeout", 300.0)
        kwargs.pop("raw", None)  # the BIS keeps these files; tens of megabytes are not archived
        super().__init__(base_url, **kwargs)
        self.modified: dict[str, datetime] = {}  # when the BIS last wrote each file read
        self._folder = tempfile.TemporaryDirectory(prefix="qufin-bis-", ignore_cleanup_errors=True)

    def close(self) -> None:
        super().close()
        self._folder.cleanup()

    def _file(self, flow: str) -> Path:
        _check_identifier(flow, "_")
        path = Path(self._folder.name) / f"{flow}.zip"
        if not path.exists():
            res = self.get(f"/static/bulk/{flow}_csv_flat.zip", {})
            path.write_bytes(res.content)
            if stamp := res.headers.get("last-modified"):
                self.modified[flow] = parsedate_to_datetime(stamp)
        return path

    def many(
        self, flow: str, key: str, start: date | None = None, version: str = DATAFLOW_VERSION
    ) -> list[SdmxSeries]:
        _check_identifier(key, "._+*")
        try:
            with zipfile.ZipFile(self._file(flow)) as archive:
                [name] = archive.namelist()
                with archive.open(name) as source:
                    return read_file(source, flow, key, start)
        except (zipfile.BadZipFile, ValueError) as exc:
            raise SdmxError(f"{flow}: the BIS file could not be read ({exc})") from None


class BisOutageClient(BisClient):
    """The API, and the download files for the rest of the run once the API is found to be down."""

    def __init__(self, *, files: BisFileClient | None = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._files = files or BisFileClient()
        self.outage: str | None = None  # the API's own error, once the files have taken over

    def close(self) -> None:
        super().close()
        self._files.close()

    def as_of(self, flow: str) -> datetime | None:
        return self._files.modified.get(flow) if self.outage else None

    def many(
        self, flow: str, key: str, start: date | None = None, version: str = DATAFLOW_VERSION
    ) -> list[SdmxSeries]:
        if self.outage is None:
            try:
                return super().many(flow, key, start, version)
            except SdmxError as exc:
                if not OUTAGE.search(str(exc)):
                    raise
                self.outage = str(exc)
        return self._files.many(flow, key, start, version)
