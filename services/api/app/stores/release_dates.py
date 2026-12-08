"""Release dates as the data supplier publishes them (rule 9).

A supplier's own release calendar says which day each report is due. The dates are kept per
supplier and report, apart from any series, so the economic calendar can use the supplier's day
instead of an estimate from the usual lag.
"""

from collections.abc import Iterable
from datetime import UTC, date, datetime

from sqlalchemy import Date, DateTime, String, delete, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.stores.db import Base, as_utc


class PublishedReleaseRow(Base):
    __tablename__ = "published_release_dates"

    source: Mapped[str] = mapped_column(String(32), primary_key=True)
    release_key: Mapped[str] = mapped_column(String(200), primary_key=True)
    release_date: Mapped[date] = mapped_column(Date, primary_key=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ReleaseDateStore:
    def __init__(self, session: Session) -> None:
        self.session = session

    def replace(
        self,
        source: str,
        release_key: str,
        dates: Iterable[date],
        since: date,
        now: datetime | None = None,
    ) -> int:
        """Replace what is stored for one report from `since` on (a supplier moves a date; the
        older ones are history and stay). Returns the number of dates stored."""
        stamp = now or datetime.now(UTC)
        self.session.execute(
            delete(PublishedReleaseRow).where(
                PublishedReleaseRow.source == source,
                PublishedReleaseRow.release_key == release_key,
                PublishedReleaseRow.release_date >= since,
            )
        )
        stored = {d for d in dates if d >= since}
        for d in sorted(stored):
            self.session.add(
                PublishedReleaseRow(
                    source=source, release_key=release_key, release_date=d, fetched_at=stamp
                )
            )
        self.session.commit()
        return len(stored)

    def dates(self, source: str, release_key: str) -> list[date]:
        return list(
            self.session.scalars(
                select(PublishedReleaseRow.release_date)
                .where(
                    PublishedReleaseRow.source == source,
                    PublishedReleaseRow.release_key == release_key,
                )
                .order_by(PublishedReleaseRow.release_date)
            )
        )

    def all(self) -> dict[tuple[str, str], list[date]]:
        found: dict[tuple[str, str], list[date]] = {}
        for row in self.session.scalars(
            select(PublishedReleaseRow).order_by(PublishedReleaseRow.release_date)
        ):
            found.setdefault((row.source, row.release_key), []).append(row.release_date)
        return found

    def last_fetched(self) -> datetime | None:
        value = self.session.scalar(select(func.max(PublishedReleaseRow.fetched_at)))
        return as_utc(value) if value else None
