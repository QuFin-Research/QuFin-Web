"""What an admin must know now: a scheduled job that stopped, a refresh that failed, no backup.

The daily check wrote these to a log file nobody read, so the automatic refresh was off for three
days unnoticed (22 to 25 Dec 2026). They are shown in the app instead, worst first.
"""

import json
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.jobs import backup, daily_check, refresh, run_log, watchdog
from app.schemas.admin import JobRun, OpsAlert
from app.stores.db import as_utc
from app.stores.held_loads import HeartbeatRow, HeldLoadStore
from app.stores.jobs import FAILED, INTERRUPTED, BlockStore

WATCH_SILENT = timedelta(minutes=45)  # it looks at least every 15 minutes, except during a run
DAILY_SILENT = timedelta(hours=26)


def _ago(silent: timedelta) -> str:
    minutes = int(silent.total_seconds() // 60)
    if minutes < 90:
        return f"{minutes} minutes"
    return f"{minutes // 60} hours" if minutes < 48 * 60 else f"{minutes // 1440} days"


def _silent(session: Session, job: str, now: datetime) -> tuple[HeartbeatRow | None, timedelta]:
    row = session.get(HeartbeatRow, job)
    return row, now - as_utc(row.last_at) if row else timedelta.max


def _list(detail: str) -> list[str]:
    try:
        found = json.loads(detail or "[]")
    except ValueError:
        return []
    return [str(f) for f in found] if isinstance(found, list) else []


def _backup(session: Session, now: datetime) -> OpsAlert | None:
    row, silent = _silent(session, backup.JOB, now)
    if row is None:
        return OpsAlert(level="error", title="No backup", detail="No daily backup has been made.")
    if silent > DAILY_SILENT:
        return OpsAlert(
            level="error", title="Backup is late", detail=f"The last one was {_ago(silent)} ago."
        )
    try:
        made = json.loads(row.detail or "{}")
    except ValueError:
        made = {}
    if made.get("problem"):
        return OpsAlert(
            level="error", title="Second backup copy failed", detail=str(made["problem"])
        )
    if not made.get("off_machine"):
        return OpsAlert(
            level="warning",
            title="Backup is on this computer only",
            detail="Set QUFIN_BACKUP_DIR to a folder on another disk or in the cloud.",
        )
    return None


def alerts(session: Session, last_run: JobRun | None, now: datetime) -> list[OpsAlert]:
    found: list[OpsAlert] = []
    running = last_run is not None and last_run.status == "running"
    row, silent = _silent(session, refresh.WATCHER, now)
    if row is None:
        found.append(
            OpsAlert(
                level="error",
                title="Automatic refresh is off",
                detail="It has not run on this database.",
            )
        )
    elif silent > WATCH_SILENT and not running:
        found.append(
            OpsAlert(
                level="error",
                title="Automatic refresh has stopped",
                detail=f"It last looked for new data {_ago(silent)} ago.",
            )
        )
    if last_run is not None and last_run.status in (FAILED, INTERRUPTED):
        bad = [s.source for s in last_run.steps if s.status in ("failed", "degraded")]
        found.append(
            OpsAlert(
                level="error",
                title=f"The last refresh {'failed' if last_run.status == FAILED else 'stopped'}",
                detail=("Sources: " + ", ".join(bad) + ".") if bad else (last_run.error or ""),
            )
        )
    failed_shown = last_run is not None and last_run.status in (FAILED, INTERRUPTED)
    found += run_log.alerts(session, now, skip_failed=failed_shown)
    for source in sorted(BlockStore(session).all()):
        found.append(
            OpsAlert(
                level="error",
                title=f"{source.upper()} refused QuFin",
                detail="It is not asked again until you clear it.",
            )
        )
    if held := len(HeldLoadStore(session).open()):
        found.append(
            OpsAlert(
                level="error",
                title=f"{held} load{'s' if held > 1 else ''} waiting for review",
                detail="The stored data stays as it was until you decide.",
            )
        )
    if missed := watchdog.late(session, now):
        more = f" and {len(missed) - 3} more" if len(missed) > 3 else ""
        found.append(
            OpsAlert(
                level="error",
                title=f"{len(missed)} release{'s are' if len(missed) > 1 else ' is'} late",
                detail="; ".join(item.text() for item in missed[:3]) + more,
            )
        )
    if vague := watchdog.undated(session, now):
        more = f" and {len(vague) - 3} more" if len(vague) > 3 else ""
        found.append(
            OpsAlert(
                level="warning",
                title=f"{len(vague)} major release{'s' if len(vague) > 1 else ''} due within "
                "48 hours without a publisher's date",
                detail="; ".join(item.text() for item in vague[:3]) + more,
            )
        )
    if (late := _backup(session, now)) is not None:
        found.append(late)
    row, silent = _silent(session, daily_check.JOB, now)
    if row is None or silent > DAILY_SILENT:
        detail = "It has never run." if row is None else f"It last ran {_ago(silent)} ago."
        found.append(OpsAlert(level="error", title="Daily check is not running", detail=detail))
    elif errors := _list(row.detail):
        found.append(
            OpsAlert(
                level="warning",
                title=f"The daily check found {len(errors)} error{'s' if len(errors) > 1 else ''}",
                detail="; ".join(errors[:3]) + ("; ..." if len(errors) > 3 else ""),
            )
        )
    return sorted(found, key=lambda a: a.level != "error")
