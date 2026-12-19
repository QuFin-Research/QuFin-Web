"""Tables of the coverage contract, the break register and the remediation records (rules 41-43)."""

from datetime import date

from sqlalchemy import Date, Float, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.stores.db import Base


class SeriesBreakRow(Base):
    """A registered discontinuity of a series (rule 42): metadata, never an edit of the data."""

    __tablename__ = "series_breaks"

    series_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    effective: Mapped[date] = mapped_column(Date, primary_key=True)
    kind: Mapped[str] = mapped_column(String(32))  # table boundary, measure change, rebase, ...
    source: Mapped[str] = mapped_column(Text)  # where the two sides come from
    adjustment_factor: Mapped[float | None] = mapped_column(Float, nullable=True)
    adjustment_applied: Mapped[str] = mapped_column(String(16), default="none")  # none | view
    difference: Mapped[str] = mapped_column(Text)  # the measure difference, in words
    registered_on: Mapped[date] = mapped_column(Date)


class RemediationRow(Base):
    """A fix to past data as a versioned catalog event (rule 43)."""

    __tablename__ = "remediation_records"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    series_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    done_on: Mapped[date] = mapped_column(Date)
    kind: Mapped[str] = mapped_column(String(32))
    periods: Mapped[str] = mapped_column(Text)  # the periods added or replaced
    source: Mapped[str] = mapped_column(Text)
    catalog_version_before: Mapped[str] = mapped_column(String(64))
    catalog_version_after: Mapped[str] = mapped_column(String(64))
    note: Mapped[str] = mapped_column(Text, default="")
