"""The daily backup of the database: a whole, tested, compressed copy, kept for some days.

SQLite's own backup call copies the file while QuFin is running, so no load has to stop. A copy
counts only once it has been opened and checked. It is kept beside the database and, when
`QUFIN_BACKUP_DIR` names a folder on another machine or in the cloud, there too: a copy on the same
disk does not survive the loss of that disk.
"""

import gzip
import json
import shutil
import sqlite3
import zipfile
from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.engine import make_url

JOB = "backup"
PREFIX, SUFFIX = "qufin-daily-", ".db.gz"
NOTES = "-private.zip"  # private/, which no repository holds, packed beside each database copy
KEEP = 7  # daily copies kept in each folder
CHUNK = 1024 * 1024


class BackupError(RuntimeError):
    """The copy could not be made or did not pass its check."""


@dataclass(frozen=True)
class BackupResult:
    file: str
    megabytes: float
    folder: str
    off_machine: str  # the second folder, empty when none is set
    problem: str = ""  # why the second copy failed, if it did

    def as_json(self) -> str:
        return json.dumps(asdict(self))


def copies(folder: Path) -> list[Path]:
    """This job's own copies, oldest first; no other file is ever counted or removed."""
    return sorted(folder.glob(f"{PREFIX}*{SUFFIX}"))


def prune(folder: Path, keep: int = KEEP) -> None:
    for old in copies(folder)[:-keep]:
        old.with_name(notes_name(old.name)).unlink(missing_ok=True)
        old.unlink()


def notes_name(name: str) -> str:
    return name.removesuffix(SUFFIX) + NOTES


def pack_notes(private: Path, target: Path) -> None:
    """The scorecard recipe and the market views, checked after packing."""
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as packed:
        for file in sorted(p for p in private.rglob("*") if p.is_file()):
            if file.name.startswith("~$"):  # Office's lock on an open file; it cannot be read
                continue
            packed.write(file, file.relative_to(private).as_posix())
    with zipfile.ZipFile(target) as packed:
        damaged = packed.testzip()
    if damaged:
        raise BackupError(f"the packed notes are damaged at {damaged}")


def _checked_copy(source: Path, target: Path) -> None:
    with (
        closing(sqlite3.connect(f"{source.resolve().as_uri()}?mode=ro", uri=True)) as live,
        closing(sqlite3.connect(target)) as copy,
    ):
        live.backup(copy)
        verdict = copy.execute("PRAGMA quick_check").fetchone()[0]
    if verdict != "ok":
        raise BackupError(f"the copy did not pass its check: {verdict}"[:200])


def _place(packed: Path, folder: Path, name: str) -> None:
    """Under a temporary name first, so a half-written file is never taken for a backup."""
    folder.mkdir(parents=True, exist_ok=True)
    part = folder / f"{name}.part"
    shutil.copyfile(packed, part)
    if part.stat().st_size != packed.stat().st_size:
        part.unlink()
        raise BackupError(f"the copy in {folder} is not complete")
    part.replace(folder / name)


def run(
    database_url: str,
    folder: Path,
    second: Path | None = None,
    now: datetime | None = None,
    private: Path | None = None,
) -> BackupResult:
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite" or not url.database or url.database == ":memory:":
        raise BackupError("only a SQLite file is backed up here; use the server's own backups")
    source = Path(url.database)
    if not source.is_file():
        raise BackupError(f"no database at {source}")
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{PREFIX}{(now or datetime.now(UTC)):%Y%m%d-%H%M%S}{SUFFIX}"
    raw, target = folder / f"{name}.raw", folder / name
    part = folder / f"{name}.part"
    try:
        _checked_copy(source, raw)
        with raw.open("rb") as plain, gzip.open(part, "wb", compresslevel=3) as packed:
            shutil.copyfileobj(plain, packed, CHUNK)
        with gzip.open(part, "rb") as packed:  # reads it all: a damaged file raises here
            size = sum(len(block) for block in iter(lambda: packed.read(CHUNK), b""))
        if size != raw.stat().st_size:
            raise BackupError("the compressed copy is not complete")
        part.replace(target)
    finally:
        raw.unlink(missing_ok=True)
        part.unlink(missing_ok=True)
    notes = folder / notes_name(name)
    if private is not None and private.is_dir():
        pack_notes(private, notes)
    prune(folder)
    problem = ""
    if second is not None:
        try:
            _place(target, second, name)
            if notes.exists():
                _place(notes, second, notes.name)
            prune(second)
        except (OSError, BackupError) as exc:
            problem = f"{type(exc).__name__}: {exc}"[:200]
    return BackupResult(
        file=name,
        megabytes=round(target.stat().st_size / CHUNK, 1),
        folder=str(folder),
        off_machine=str(second) if second is not None and not problem else "",
        problem=problem,
    )
