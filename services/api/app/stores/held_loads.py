"""Loads held for review (rule 41) and the heartbeats of the scheduled jobs (rule 36).

A load that fails its checks is not written: what the source returned is kept here with the
reasons, and the stored series stays as it was. The owner accepts it (the next load that agrees
with the accepted values is written) or rejects it.
"""

import json
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime

from sqlalchemy import Date, DateTime, Index, Integer, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.stores.db import Base

HELD, ACCEPTED, REJECTED, APPLIED, CLEARED = "held", "accepted", "rejected", "applied", "cleared"


class HeldLoadRow(Base):
    __tablename__ = "held_loads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    series_id: Mapped[str] = mapped_column(String(64))
    held_on: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(12))
    kinds: Mapped[str] = mapped_column(String(160))
    detail: Mapped[str] = mapped_column(Text)
    values_json: Mapped[str] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decision: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (Index("ix_held_loads_series", "series_id", "status"),)

    def values(self) -> dict[date, float | None]:
        return {date.fromisoformat(p): v for p, v in json.loads(self.values_json)}


class HeartbeatRow(Base):
    """When a scheduled job last ran, so another job can notice that it stopped."""

    __tablename__ = "heartbeats"

    job: Mapped[str] = mapped_column(String(32), primary_key=True)
    last_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    detail: Mapped[str] = mapped_column(Text, default="")


class HeldLoadStore:
    def __init__(self, session: Session) -> None:
        self.session = session

    def latest(self, series_id: str, status: str) -> HeldLoadRow | None:
        return self.session.scalars(
            select(HeldLoadRow)
            .where(HeldLoadRow.series_id == series_id, HeldLoadRow.status == status)
            .order_by(HeldLoadRow.id.desc())
        ).first()

    def open(self) -> Sequence[HeldLoadRow]:
        return self.session.scalars(
            select(HeldLoadRow).where(HeldLoadRow.status == HELD).order_by(HeldLoadRow.id)
        ).all()

    def hold(
        self,
        series_id: str,
        kinds: Sequence[str],
        detail: str,
        values: Mapping[date, float | None],
        today: date,
    ) -> None:
        """Keep one open row per series: a later held load replaces the earlier one."""
        row = self.latest(series_id, HELD)
        if row is None:
            row = HeldLoadRow(series_id=series_id, status=HELD)
            self.session.add(row)
        row.held_on, row.kinds, row.detail = today, ", ".join(kinds)[:160], detail
        row.values_json = json.dumps([[p.isoformat(), v] for p, v in sorted(values.items())])
        self.session.commit()

    def decide(self, series_id: str, status: str, reason: str) -> bool:
        row = self.latest(series_id, HELD)
        if row is None:
            return False
        row.status, row.decision, row.decided_at = status, reason, datetime.now(UTC)
        self.session.commit()
        return True

    def settle(self, series_id: str) -> None:
        """A load was written: the accepted one is applied, and an open one no longer stands.
        The caller commits."""
        for old, new in ((ACCEPTED, APPLIED), (HELD, CLEARED)):
            for row in self.session.scalars(
                select(HeldLoadRow).where(
                    HeldLoadRow.series_id == series_id, HeldLoadRow.status == old
                )
            ):
                row.status = new


def beat(session: Session, job: str, detail: str = "", now: datetime | None = None) -> None:
    session.merge(HeartbeatRow(job=job, last_at=now or datetime.now(UTC), detail=detail))
    session.commit()
