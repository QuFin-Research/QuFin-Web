"""Job runs: one row per manual or scheduled data refresh, so the admin panel can say what ran."""

import json
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import DateTime, Index, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.schemas.admin import JobRun, JobStep
from app.stores.db import Base, as_utc

RUNNING = "running"
SUCCEEDED = "succeeded"
FAILED = "failed"
INTERRUPTED = "interrupted"  # the process stopped before the run finished


class JobRunRow(Base):
    __tablename__ = "job_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    job: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(12))
    requested_by: Mapped[str] = mapped_column(String(254))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    steps_json: Mapped[str] = mapped_column(Text, default="[]")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (Index("ix_job_runs_started", "started_at"),)


class RefreshAttemptRow(Base):
    """When a series was last asked of its source, so a scheduler that ticks every 15 minutes does
    not ask again too soon (rules 28 and 35). One row per series; `episode` is the last period the
    series held when it was asked: a new period starts a new episode and a fresh back-off."""

    __tablename__ = "refresh_attempts"

    series_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    episode: Mapped[str] = mapped_column(String(10))
    first_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AttemptStore:
    def __init__(self, session: Session) -> None:
        self.session = session

    def all(self) -> dict[str, RefreshAttemptRow]:
        return {r.series_id: r for r in self.session.scalars(select(RefreshAttemptRow)).all()}

    def record(self, episodes: dict[str, str], now: datetime) -> None:
        """Note that these series (with the episode each is in) were asked at `now`."""
        existing = self.all()
        for series_id, episode in episodes.items():
            row = existing.get(series_id)
            if row is None:
                self.session.add(
                    RefreshAttemptRow(
                        series_id=series_id,
                        episode=episode,
                        first_attempt_at=now,
                        last_attempt_at=now,
                    )
                )
            elif row.episode != episode:
                row.episode, row.first_attempt_at, row.last_attempt_at = episode, now, now
            else:
                row.last_attempt_at = now
        self.session.commit()


class SupplierBlockRow(Base):
    """A supplier that refused (a 403, or a 429 that outlasted the retry ladder): an incident under
    rule 28. No later run calls it until the owner clears the incident."""

    __tablename__ = "supplier_blocks"

    source: Mapped[str] = mapped_column(String(32), primary_key=True)
    reason: Mapped[str] = mapped_column(Text)
    blocked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class BlockStore:
    def __init__(self, session: Session) -> None:
        self.session = session

    def all(self) -> dict[str, SupplierBlockRow]:
        return {r.source: r for r in self.session.scalars(select(SupplierBlockRow)).all()}

    def block(self, source: str, reason: str, now: datetime | None = None) -> None:
        row = self.session.get(SupplierBlockRow, source)
        if row is None:  # the first refusal is kept: it is the incident
            self.session.add(
                SupplierBlockRow(
                    source=source, reason=reason[:300], blocked_at=now or datetime.now(UTC)
                )
            )
            self.session.commit()

    def clear(self, source: str) -> bool:
        """The owner has dealt with the cause. Returns whether the supplier was blocked."""
        row = self.session.get(SupplierBlockRow, source)
        if row is None:
            return False
        self.session.delete(row)
        self.session.commit()
        return True


def _run(row: JobRunRow) -> JobRun:
    return JobRun(
        id=row.id,
        job=row.job,
        status=row.status,  # type: ignore[arg-type]
        requested_by=row.requested_by,
        started_at=as_utc(row.started_at),
        finished_at=as_utc(row.finished_at) if row.finished_at else None,
        steps=[JobStep(**s) for s in json.loads(row.steps_json)],
        error=row.error,
    )


class JobStore:
    def __init__(self, session: Session) -> None:
        self.session = session

    def start(self, job: str, requested_by: str, now: datetime | None = None) -> JobRun:
        row = JobRunRow(
            id=str(uuid.uuid4()),
            job=job,
            status=RUNNING,
            requested_by=requested_by,
            started_at=now or datetime.now(UTC),
        )
        self.session.add(row)
        self.session.commit()
        return _run(row)

    def running(
        self, stale_after: timedelta, now: datetime | None = None, besides: str | None = None
    ) -> JobRun | None:
        """The run in progress, leaving out those `besides` asked for. A run older than
        `stale_after` is marked interrupted: the server that started it can no longer be
        running it."""
        now = now or datetime.now(UTC)
        rows = self.session.scalars(select(JobRunRow).where(JobRunRow.status == RUNNING)).all()
        live = None
        for row in rows:
            if now - as_utc(row.started_at) > stale_after:
                row.status, row.finished_at = INTERRUPTED, now
                row.error = "The run did not finish: the server stopped or it ran too long"
            elif row.requested_by != besides:
                live = row
        self.session.commit()
        return _run(live) if live else None

    def asked_by_others(self, requested_by: str, stale_after: timedelta, now: datetime) -> set[str]:
        """The suppliers that another requester's running refresh asks (the panel's button)."""
        rows = self.session.scalars(
            select(JobRunRow).where(
                JobRunRow.status == RUNNING,
                JobRunRow.requested_by != requested_by,
                JobRunRow.started_at > now - stale_after,
            )
        )
        return {s["source"] for row in rows for s in json.loads(row.steps_json)}

    def interrupt(self, requested_by: str, now: datetime | None = None) -> int:
        """Close the runs a requester left open. Only its lock holder may call this: holding the
        lock proves that no other run of that requester is alive."""
        rows = self.session.scalars(
            select(JobRunRow).where(
                JobRunRow.status == RUNNING, JobRunRow.requested_by == requested_by
            )
        ).all()
        for row in rows:
            row.status, row.finished_at = INTERRUPTED, now or datetime.now(UTC)
            row.error = "The run did not finish: the program that ran it was closed"
        self.session.commit()
        return len(rows)

    def set_steps(self, run_id: str, steps: list[JobStep]) -> None:
        row = self.session.get(JobRunRow, run_id)
        if row is not None:
            row.steps_json = json.dumps([s.model_dump(by_alias=False, mode="json") for s in steps])
            self.session.commit()

    def finish(
        self, run_id: str, status: str, error: str | None = None, now: datetime | None = None
    ) -> None:
        row = self.session.get(JobRunRow, run_id)
        if row is not None:
            row.status, row.error = status, error
            row.finished_at = now or datetime.now(UTC)
            self.session.commit()

    def get(self, run_id: str) -> JobRun | None:
        row = self.session.get(JobRunRow, run_id)
        return _run(row) if row else None

    def recent(self, limit: int = 10) -> list[JobRun]:
        rows = self.session.scalars(
            select(JobRunRow).order_by(JobRunRow.started_at.desc()).limit(limit)
        )
        return [_run(r) for r in rows]

    def last_run(self, job: str, besides: str) -> JobRun | None:
        """The newest run that `besides` did not ask for."""
        row = self.session.scalars(
            select(JobRunRow)
            .where(JobRunRow.job == job, JobRunRow.requested_by != besides)
            .order_by(JobRunRow.started_at.desc())
            .limit(1)
        ).first()
        return _run(row) if row else None
