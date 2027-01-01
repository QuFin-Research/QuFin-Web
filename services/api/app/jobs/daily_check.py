"""The doctor on a schedule of its own (rule 36): nothing here depends on the refresh running.

It runs every check, reads the recorded series at their sources, notices when the refresh has gone
quiet, and alerts on what is new since the last run, so a known defect does not hide a fresh one.
The doctor's findings are printed and kept before the sources are read: that part is long, and a
run stopped half way must not lose them.
"""

import json
import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.jobs import doctor, source_check
from app.jobs.backup import JOB as BACKUP
from app.jobs.refresh import WATCHER
from app.stores.db import patiently
from app.stores.held_loads import HeartbeatRow, beat
from app.stores.macro import MacroSeriesRow, MacroStore
from app.stores.taxonomy import EconomicEventRow

JOB = "daily-check"
EXPECTED = (WATCHER, BACKUP)  # the automatic refresh and the backup


@dataclass(frozen=True)
class DailyResult:
    errors: list[str]
    alerts: list[str]  # new since the last run, and any scheduled job that stopped


def releasing_now(session: Session, now: datetime) -> frozenset[str]:
    """Suppliers with a release in the last half hour or the next hour: the refresh needs them."""
    rows = session.execute(
        select(MacroSeriesRow.source)
        .join(EconomicEventRow, EconomicEventRow.series_id == MacroSeriesRow.id)
        .where(
            EconomicEventRow.release_at > now - timedelta(minutes=30),
            EconomicEventRow.release_at < now + timedelta(hours=1),
        )
        .distinct()
    )
    return frozenset(source for (source,) in rows)


def run(
    session: Session,
    today: date,
    client_for: Callable[[str], Any],
    say: Callable[[str], Any] = lambda _text: None,
) -> DailyResult:
    before = patiently(session, lambda: session.get(HeartbeatRow, JOB))
    known = set(json.loads(before.detail or "[]")) if before else set()
    patiently(session, MacroStore(session).analyze)  # the refresh's steps leave it to this run
    report = patiently(session, lambda: doctor.run(session, today))
    errors = [f"{f.check}: {f.subject}" for f in report.errors]
    say(f"daily check {today}\n{doctor.format_report(report)}")
    so_far = [
        *errors,
        *patiently(session, lambda: source_check.differing(source_check.known(session))),
    ]
    patiently(session, lambda: beat(session, JOB, json.dumps(so_far)))
    releasing = patiently(session, lambda: releasing_now(session, datetime.now(UTC)))
    sources = source_check.run(session, today, client_for, releasing=releasing)
    errors += sources.errors
    lines = [
        *sources.lines,
        f"source-check: {sources.read} series read, {sources.waiting} of today's share left",
    ]
    for job in EXPECTED:  # one that ran and then went quiet is the doctor's to report
        if session.get(HeartbeatRow, job) is None:
            errors.append(f"schedule: {job}")
            lines.append(f"{job}: no heartbeat, it has not run yet")
    alerts = [e for e in errors if e not in known or e.startswith("schedule:")]
    patiently(session, lambda: beat(session, JOB, json.dumps(errors)))
    lines.append(f"daily-check: {len(errors)} errors, {len(alerts)} to look at now")
    say("\n".join([*lines, *(f"  ! {a}" for a in alerts)]))
    return DailyResult(errors, alerts)


_BALLOON = (
    "Add-Type -AssemblyName System.Windows.Forms;"
    "$n = New-Object System.Windows.Forms.NotifyIcon;"
    "$n.Icon = [System.Drawing.SystemIcons]::Warning; $n.Visible = $true;"
    "$n.ShowBalloonTip(10000, 'QuFin data check', $env:QUFIN_ALERT, 'Warning');"
    "Start-Sleep -Seconds 10; $n.Dispose()"
)


def notify(alerts: list[str]) -> None:
    """A Windows notification; the text goes through the environment, never into the command."""
    if sys.platform != "win32":
        return
    shown = "; ".join(alerts[:3]) + (f" and {len(alerts) - 3} more" if len(alerts) > 3 else "")
    subprocess.run(  # noqa: S603 - fixed command
        ["powershell.exe", "-NoProfile", "-WindowStyle", "Hidden", "-Command", _BALLOON],  # noqa: S607
        env={**os.environ, "QUFIN_ALERT": shown[:240]},
        check=False,
        timeout=60,
    )
