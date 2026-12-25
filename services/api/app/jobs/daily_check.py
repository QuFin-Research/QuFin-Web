"""The doctor on a schedule of its own (rule 36): nothing here depends on the refresh running.

It runs every check, reads the recorded series at their sources, notices when the refresh has gone
quiet, and alerts on what is new since the last run, so a known defect does not hide a fresh one.
"""

import json
import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.jobs import doctor
from app.jobs.backup import JOB as BACKUP
from app.jobs.refresh import WATCHER
from app.jobs.verify_coverage import verify_coverage
from app.stores.held_loads import HeartbeatRow, beat

JOB = "daily-check"
EXPECTED = (WATCHER, BACKUP)  # the automatic refresh and the backup


@dataclass(frozen=True)
class DailyResult:
    report: str
    errors: list[str]
    alerts: list[str]  # new since the last run, and any scheduled job that stopped


def run(session: Session, today: date, client_for: Callable[[str], Any]) -> DailyResult:
    before = session.get(HeartbeatRow, JOB)
    known = set(json.loads(before.detail or "[]")) if before else set()
    report = doctor.run(session, today)
    lines, failures = verify_coverage(session, client_for)
    errors = [f"{f.check}: {f.subject}" for f in report.errors]
    errors += [f"source differs: {series_id}" for series_id in failures]
    for job in EXPECTED:  # one that ran and then went quiet is the doctor's to report
        if session.get(HeartbeatRow, job) is None:
            errors.append(f"schedule: {job}")
            lines.append(f"{job}: no heartbeat, it has not run yet")
    alerts = [e for e in errors if e not in known or e.startswith("schedule:")]
    beat(session, JOB, json.dumps(errors))
    text = "\n".join(
        [
            f"daily check {today}",
            doctor.format_report(report),
            *lines,
            f"daily-check: {len(errors)} errors, {len(alerts)} to look at now",
            *(f"  ! {a}" for a in alerts),
        ]
    )
    return DailyResult(text, errors, alerts)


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
