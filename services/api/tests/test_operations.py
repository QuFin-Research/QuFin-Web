"""The scheduled jobs: a stopped refresh recovers by itself, a backup is whole, and an admin is
told in the app when either has failed."""

import gzip
import json
import os
import sqlite3
import zipfile
from contextlib import closing
from datetime import UTC, datetime, timedelta

import pytest

from app.jobs import backup, daily_check, ops_alerts, refresh
from app.stores.held_loads import beat
from app.stores.jobs import FAILED, INTERRUPTED, BlockStore, JobStore
from tests.test_macro_api import db_session  # noqa: F401

NOW = datetime(2026, 12, 25, 12, tzinfo=UTC)


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "live.db"
    with closing(sqlite3.connect(path)) as con:
        con.execute("CREATE TABLE t (x INTEGER)")
        con.executemany("INSERT INTO t VALUES (?)", [(i,) for i in range(1000)])
        con.commit()
    return f"sqlite:///{path.as_posix()}"


def test_a_backup_can_be_opened_and_holds_every_row(database, tmp_path):
    here, away = tmp_path / "here", tmp_path / "away"
    made = backup.run(database, here, away, NOW)
    assert made.off_machine == str(away) and not made.problem
    for folder in (here, away):
        assert [p.name for p in folder.iterdir()] == [made.file]  # no temporary file is left
        restored = tmp_path / f"{folder.name}.db"
        restored.write_bytes(gzip.decompress((folder / made.file).read_bytes()))
        with closing(sqlite3.connect(restored)) as con:
            assert con.execute("SELECT COUNT(*), SUM(x) FROM t").fetchone() == (1000, 499500)


def test_old_backups_go_and_other_files_stay(database, tmp_path):
    here = tmp_path / "here"
    here.mkdir()
    (here / "qufin.before-something.db").write_text("mine")
    for day in range(backup.KEEP + 3):
        last = backup.run(database, here, None, NOW + timedelta(days=day))
    assert len(backup.copies(here)) == backup.KEEP and backup.copies(here)[-1].name == last.file
    assert (here / "qufin.before-something.db").exists()


def test_private_notes_are_packed_beside_each_copy_and_leave_with_it(database, tmp_path):
    private, here, away = (tmp_path / n for n in ("private", "here", "away"))
    (private / "research").mkdir(parents=True)
    (private / "research" / "view.md").write_text("a view", encoding="utf-8")
    for day in range(backup.KEEP + 2):
        backup.run(database, here, away, NOW + timedelta(days=day), private)
    for folder in (here, away):
        packed = sorted(folder.glob(f"*{backup.NOTES}"))
        assert len(packed) == len(backup.copies(folder)) == backup.KEEP
        with zipfile.ZipFile(packed[-1]) as notes:
            assert notes.read("research/view.md") == b"a view"


def test_a_failed_second_copy_is_reported_and_the_first_is_kept(database, tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("a file, not a folder")
    made = backup.run(database, tmp_path / "here", blocker / "away", NOW)
    assert made.problem and not made.off_machine
    assert len(backup.copies(tmp_path / "here")) == 1


def test_an_open_office_file_does_not_stop_the_notes(tmp_path):
    private = tmp_path / "private"
    private.mkdir()
    for name in ("list.xlsx", "~$list.xlsx"):  # Office keeps the second while the first is open
        (private / name).write_bytes(b"x")
    backup.pack_notes(private, tmp_path / "notes.zip")
    with zipfile.ZipFile(tmp_path / "notes.zip") as packed:
        assert packed.namelist() == ["list.xlsx"]


def test_a_missing_database_is_an_error_not_an_empty_backup(tmp_path):
    with pytest.raises(backup.BackupError):
        backup.run(f"sqlite:///{(tmp_path / 'none.db').as_posix()}", tmp_path / "here")


def test_the_lock_of_a_closed_program_is_replaced_at_once(tmp_path):
    lock = tmp_path / ".refresh.lock"
    lock.write_text(str(os.getpid()))
    with refresh.single_instance(lock, 3600) as taken:
        assert taken is False  # alive
    lock.write_text("4194301")  # no such process
    with refresh.single_instance(lock, 3600) as taken:
        assert taken is True


def test_only_the_schedulers_own_open_runs_are_closed(db_session):  # noqa: F811
    jobs = JobStore(db_session)
    dead = jobs.start(refresh.JOB, "scheduler", NOW)
    button = jobs.start(refresh.JOB, "admin@example.com", NOW)
    assert jobs.interrupt("scheduler", NOW) == 1
    assert jobs.get(dead.id).status == INTERRUPTED
    assert jobs.get(button.id).status == "running"


def _healthy(session):
    beat(session, refresh.WATCHER, now=NOW)
    beat(session, daily_check.JOB, "[]", now=NOW)
    beat(session, backup.JOB, json.dumps({"off_machine": "D:/x", "problem": ""}), now=NOW)


def titles(session, now, run=None):
    return [a.title for a in ops_alerts.alerts(session, run, now)]


def test_nothing_is_shown_when_everything_runs(db_session):  # noqa: F811
    _healthy(db_session)
    assert titles(db_session, NOW + timedelta(minutes=20)) == []


def test_a_stopped_refresh_is_shown_even_after_the_button_was_used(db_session):  # noqa: F811
    _healthy(db_session)
    later = NOW + timedelta(hours=3)
    beat(db_session, refresh.HEARTBEAT, now=later)  # the button
    assert titles(db_session, later) == ["Automatic refresh has stopped"]
    run = JobStore(db_session).start(refresh.JOB, "scheduler", later)
    assert titles(db_session, later, run) == []  # a long run is not a stopped one


def test_failures_come_before_warnings(db_session):  # noqa: F811
    _healthy(db_session)
    beat(db_session, daily_check.JOB, json.dumps(["frozen or overdue: X"]), now=NOW)
    beat(db_session, backup.JOB, json.dumps({"off_machine": ""}), now=NOW)
    BlockStore(db_session).block("oecd", "403", NOW)
    jobs = JobStore(db_session)
    run = jobs.start(refresh.JOB, "scheduler", NOW)
    jobs.finish(run.id, FAILED, "1 of 14 steps failed", NOW)
    assert titles(db_session, NOW, jobs.get(run.id)) == [
        "The last refresh failed",
        "OECD refused QuFin",
        "Backup is on this computer only",
        "The daily check found 1 error",
    ]


def test_a_fresh_database_says_what_never_ran(db_session):  # noqa: F811
    assert titles(db_session, NOW) == [
        "Automatic refresh is off",
        "No backup",
        "Daily check is not running",
    ]


def test_one_failed_look_does_not_end_the_watcher(monkeypatch, capsys):
    import argparse

    from app import cli

    looks, waits = [], []

    def look(_running):
        looks.append(1)
        raise sqlite3.OperationalError("database is locked")

    def wait(seconds):
        waits.append(seconds)
        if len(waits) == 2:
            raise KeyboardInterrupt

    monkeypatch.setattr(cli, "_watch_tick", look)
    monkeypatch.setattr(cli.time, "sleep", wait)
    assert cli._refresh(argparse.Namespace(watch=True, force=False)) == 0
    assert len(looks) == 2 and waits[0] == refresh.WATCH_TICK.total_seconds()
    assert "database is locked" in capsys.readouterr().out
