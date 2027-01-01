"""Point-in-time macro data.

Every observation is stored with the real-time period in which it was the published value,
the way ALFRED models vintages: a row is what the public knew about `period` from
`realtime_start` to `realtime_end` (inclusive). A revision closes the old row and opens a new
one. Asking "what was known on day D" is then a range filter, which keeps backtests and
scorecards free of look-ahead from later revisions.
"""

import logging
import os
from collections import defaultdict
from collections.abc import Callable, Collection, Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import (
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    bindparam,
    delete,
    func,
    select,
    text,
    update,
)
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.connectors.throttle import RUN_ENV
from app.data.aliases import ALIAS_BY_ID, ALIASES, Alias
from app.data.placeholder_zeros import PLACEHOLDER_ZEROS, is_placeholder, without_placeholders
from app.data.publishers import canonical_publisher
from app.data.taxonomy import TaxonomyError, canonical_code, pillar_for, scale_of
from app.domain.admission import admission_problems, needs_record
from app.domain.load_checks import OF_THE_LOAD_ALONE, LoadHeld, load_problems
from app.domain.units import classify
from app.stores.db import Base, as_utc
from app.stores.held_loads import ACCEPTED, HeldLoadStore

log = logging.getLogger(__name__)

# ALFRED's marker for "still the current value".
# Set for a step of a refresh: its checks, and `MacroStore.analyze`, are left to later.
DEFER_ENV = "QUFIN_DEFER_RELEASE_CHECK"
OPEN_END = date(9999, 12, 31)


class MacroSeriesRow(Base):
    __tablename__ = "macro_series"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(Text)
    units: Mapped[str] = mapped_column(String(255))
    frequency: Mapped[str] = mapped_column(String(32))
    seasonal_adjustment: Mapped[str] = mapped_column(String(64))
    country: Mapped[str] = mapped_column(String(2), index=True)
    dimension: Mapped[str] = mapped_column(String(16), index=True)
    # Business-cycle timing: leading, coincident or lagging; None when it is neither.
    cycle: Mapped[str | None] = mapped_column(String(16), nullable=True)
    # Who produces the data (e.g. "University of Michigan") and the release it comes in.
    source_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # The organisation behind source_name, one spelling each (app/data/publishers.py).
    publisher: Mapped[str | None] = mapped_column(String(255), nullable=True)
    release_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # The day the supplier was last asked which release and producers these are (FRED only).
    release_checked: Mapped[date | None] = mapped_column(Date, nullable=True)
    # FRED's note when it publishes later than the source, e.g. "delayed by 1 month".
    delay_notice: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Derived from `units` at every ingest (app/domain/units.py, rule 23).
    unit_kind: Mapped[str | None] = mapped_column(String(24), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    last_updated: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Coverage, stored at ingest so listing series never aggregates the observations.
    first_period: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_period: Mapped[date | None] = mapped_column(Date, nullable=True)
    vintage_rows: Mapped[int] = mapped_column(Integer, default=0)
    # Canonical taxonomy (app/data/taxonomy.py): ISO3.PILLAR.INDICATOR.FREQ.ADJ, the pillar it
    # belongs to, and the multiplier in the units text (Millions of Dollars -> 1e6).
    canonical_code: Mapped[str | None] = mapped_column(String(96), nullable=True)
    pillar: Mapped[str | None] = mapped_column(String(16), nullable=True)
    scale: Mapped[float] = mapped_column(Float, default=1.0, server_default="1")
    # live: served. retired: a pair's previous source, read only for as-of dates before the change
    # (rule 16). staged: a candidate being timed, never served or scored (rule 38).
    lifecycle: Mapped[str] = mapped_column(String(8), default="live", server_default="live")
    retired_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    # The source's declared coverage (rule 41): the earliest and latest period it offers, its
    # frequency, the date the offer was read, and the rule 40 both-ends record that shows it.
    declared_first: Mapped[date | None] = mapped_column(Date, nullable=True)
    declared_last: Mapped[date | None] = mapped_column(Date, nullable=True)
    declared_frequency: Mapped[str | None] = mapped_column(String(16), nullable=True)
    declaration_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    declaration_ref: Mapped[str | None] = mapped_column(String(160), nullable=True)

    __table_args__ = (
        Index("ix_macro_series_canonical_code", "canonical_code", unique=True),
        Index("ix_macro_series_pillar", "pillar"),
    )


class MacroObservationRow(Base):
    __tablename__ = "macro_observations"

    series_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("macro_series.id", ondelete="CASCADE"), primary_key=True
    )
    period: Mapped[date] = mapped_column(Date, primary_key=True)
    realtime_start: Mapped[date] = mapped_column(Date, primary_key=True)
    realtime_end: Mapped[date] = mapped_column(Date)
    # None where the source published "no value" for that vintage.
    value: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Every hot query is served by an index (tests/test_query_plans.py):
    # - the primary key (series_id, period, realtime_start): one period's revisions;
    # - asof_end: the latest view (realtime_end = open) of one series over a period range;
    # - asof / asof_end: a series as published on a date, from either end of the vintage range
    #   (the planner picks the narrower one after ANALYZE);
    # - period: first releases of every series since a date.
    __table_args__ = (
        Index("ix_macro_observations_asof", "series_id", "realtime_start", "realtime_end"),
        Index("ix_macro_observations_asof_end", "series_id", "realtime_end", "period"),
        Index("ix_macro_observations_period", "period", "series_id", "realtime_start"),
    )


class ArrivalRow(Base):
    """The second a figure was first seen, appended and never changed. Only figures that arrive
    after a series' first load are noted: history read at once says nothing about speed."""

    __tablename__ = "arrivals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    series_id: Mapped[str] = mapped_column(String(64))
    period: Mapped[date] = mapped_column(Date)
    value: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(32))
    first_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # the refresh run that brought it; None when a command run by hand did
    run: Mapped[str | None] = mapped_column(String(36), nullable=True)
    # what the period held until then; None for a period that is new
    before: Mapped[float | None] = mapped_column(Float, nullable=True)

    __table_args__ = (
        Index("ix_arrivals_series", "series_id", "period"),
        Index("ix_arrivals_run", "run"),
    )


@dataclass(frozen=True)
class SeriesMeta:
    id: str
    source: str
    title: str
    units: str
    frequency: str
    seasonal_adjustment: str
    country: str
    dimension: str
    last_updated: datetime | None
    cycle: str | None = None
    source_name: str | None = None
    release_name: str | None = None
    delay_notice: str | None = None
    # Derived from `units` when stored; not set by ingest jobs (rule 23).
    unit_kind: str | None = None
    currency: str | None = None
    # Derived from the catalog and the source's own frequency and adjustment when stored.
    canonical_code: str | None = None
    pillar: str | None = None
    scale: float = 1.0
    publisher: str | None = None
    release_checked: date | None = None  # when the supplier was last asked for the release


@dataclass(frozen=True)
class Vintage:
    """One published value of one period, valid over [realtime_start, realtime_end]."""

    period: date
    realtime_start: date
    realtime_end: date
    value: float | None


@dataclass(frozen=True)
class SeriesSummary:
    meta: SeriesMeta
    ingested_at: datetime
    first_period: date | None
    last_period: date | None
    vintage_rows: int


def _meta(row: MacroSeriesRow) -> SeriesMeta:
    return SeriesMeta(
        id=row.id,
        source=row.source,
        title=row.title,
        units=row.units,
        frequency=row.frequency,
        seasonal_adjustment=row.seasonal_adjustment,
        country=row.country,
        dimension=row.dimension,
        cycle=row.cycle,
        source_name=row.source_name,
        publisher=row.publisher,
        release_name=row.release_name,
        delay_notice=row.delay_notice,
        unit_kind=row.unit_kind,
        currency=row.currency,
        canonical_code=row.canonical_code,
        pillar=row.pillar,
        scale=row.scale,
        last_updated=as_utc(row.last_updated) if row.last_updated else None,
    )


class MacroStore:
    def __init__(self, session: Session) -> None:
        self.session = session

    # --- writes (ingestion) ----------------------------------------------------------------

    def _admit(
        self,
        meta: SeriesMeta,
        incoming: dict[date, float | None],
        today: date,
        since: date | None = None,
    ) -> str:
        """The gate every load passes before anything is written (rules 41 and 45). Returns the
        lifecycle a new row takes: a series that needs an intake record starts in staging and is
        served only once `publish` has checked it. Raises LoadHeld and writes nothing otherwise."""
        row = self.session.get(MacroSeriesRow, meta.id)
        gated = needs_record(meta.id)
        if gated and (row is None or row.lifecycle != "live"):
            missing = admission_problems(meta.id, today)
            if missing:
                raise LoadHeld("not loaded, " + "; ".join(missing))
        stored = {
            r.period: r.value
            for r in self.session.scalars(
                select(MacroObservationRow).where(
                    MacroObservationRow.series_id == meta.id,
                    MacroObservationRow.realtime_end == OPEN_END,
                )
            )
        }
        problems = load_problems(incoming, stored, meta.frequency, today, since)
        held = HeldLoadStore(self.session)
        accepted = held.latest(meta.id, ACCEPTED) if problems else None
        if accepted is not None:
            known = OF_THE_LOAD_ALONE & set(accepted.kinds.split(", "))
            problems = [
                p
                for p in load_problems(incoming, accepted.values(), meta.frequency, today, since)
                if p.kind not in known
            ]
        if problems:
            kinds = [p.kind for p in problems]
            self.session.rollback()
            held.hold(
                meta.id,
                kinds,
                "; ".join(f"{p.kind}: {p.detail}" for p in problems),
                incoming,
                today,
            )
            log.warning("Load of %s held for review: %s", meta.id, "; ".join(kinds))
            # No figures here: the refresh reads this text for HTTP status codes.
            raise LoadHeld(f"held for review ({', '.join(kinds)}); see `held-loads`")
        held.settle(meta.id)
        return "staged" if gated and row is None else "live"

    def _drop_placeholders(self, series_id: str) -> None:
        """Remove zeros stored before they were known to mean "no figure". Part of the load: if
        the load is held, nothing is removed."""
        if series_id not in PLACEHOLDER_ZEROS:
            return
        first, last, _ = PLACEHOLDER_ZEROS[series_id]
        self.session.execute(
            delete(MacroObservationRow).where(
                MacroObservationRow.series_id == series_id,
                MacroObservationRow.period.between(first, last),
                MacroObservationRow.value == 0,
            )
        )

    def delete_series(self, series_id: str) -> None:
        """Remove a series and all its vintages (e.g. dropped from the catalog as redundant)."""
        self.session.execute(
            delete(MacroObservationRow).where(MacroObservationRow.series_id == series_id)
        )
        row = self.session.get(MacroSeriesRow, series_id)
        if row is not None:
            self.session.delete(row)
        self.session.commit()

    def _difference(
        self, series_id: str, vintages: list[Vintage]
    ) -> tuple[list[Vintage], list[Vintage], list[tuple[date, date]]]:
        """What writing `vintages` would change: rows to add, rows to correct and the (period,
        realtime_start) of rows the source no longer lists. Reading them writes nothing."""
        table = MacroObservationRow
        columns = (table.period, table.realtime_start, table.realtime_end, table.value)
        with self.session.no_autoflush:
            held = self.session.execute(select(*columns).where(table.series_id == series_id))
            stored = {(p, s): (e, v) for p, s, e, v in held}
        added, changed, listed = [], [], set()
        for v in vintages:
            key = (v.period, v.realtime_start)
            listed.add(key)
            if key not in stored:
                added.append(v)
            elif stored[key] != (v.realtime_end, v.value):
                changed.append(v)
        if len(listed) != len(vintages):  # correcting row by row would keep the last one unsaid
            raise ValueError(f"{series_id}: two rows for one period and release day")
        return added, changed, [key for key in stored if key not in listed]

    def _apply(
        self,
        series_id: str,
        added: list[Vintage],
        changed: list[Vintage],
        gone: list[tuple[date, date]],
    ) -> None:
        if gone:
            table = MacroObservationRow
            self.session.connection().execute(
                delete(table).where(
                    table.series_id == series_id,
                    table.period == bindparam("gone_period"),
                    table.realtime_start == bindparam("gone_start"),
                ),
                [{"gone_period": p, "gone_start": s} for p, s in gone],
            )
        if changed:
            self.session.execute(
                update(MacroObservationRow),
                [self._columns(series_id, v) for v in changed],
            )
        self.session.add_all(MacroObservationRow(**self._columns(series_id, v)) for v in added)

    @staticmethod
    def _columns(series_id: str, v: Vintage) -> dict:
        return {
            "series_id": series_id,
            "period": v.period,
            "realtime_start": v.realtime_start,
            "realtime_end": v.realtime_end,
            "value": v.value,
        }

    def keep_if_unchanged(self, series_id: str, last_updated: datetime | None) -> int | None:
        """The stored vintage rows, and the load recorded, when the source's history carries the
        same update stamp as the one stored. None when it has to be read."""
        row = self.session.get(MacroSeriesRow, series_id)
        if row is None or last_updated is None or row.last_updated is None:
            return None
        # SQLite keeps the clock time and drops the offset, so the clock times are compared.
        if row.last_updated.replace(tzinfo=None) != last_updated.replace(tzinfo=None):
            return None
        row.ingested_at = datetime.now(UTC)
        self.session.commit()
        return row.vintage_rows

    def replace_series(
        self, meta: SeriesMeta, vintages: Iterable[Vintage], today: date | None = None
    ) -> int:
        """Store a series and its full vintage history, replacing what was there.

        ALFRED returns the complete history on every fetch; only the rows that differ from what is
        stored are written, in one transaction. Returns the number of vintage rows.
        """
        vintages = [v for v in vintages if not is_placeholder(meta.id, v.period, v.value)]
        # Read before anything is written: writing an unchanged history back would hold the
        # database for seconds a series, and the suppliers loading beside this one give up.
        added, changed, gone = self._difference(meta.id, vintages)
        unchanged = not (added or changed or gone)
        lifecycle = self._admit(
            meta,
            {v.period: v.value for v in vintages if v.realtime_end == OPEN_END},
            today or datetime.now(UTC).date(),
        )
        rows = [
            MacroObservationRow(
                series_id=meta.id,
                period=v.period,
                realtime_start=v.realtime_start,
                realtime_end=v.realtime_end,
                value=v.value,
            )
            for v in vintages
        ]
        series = self._upsert_meta(meta, lifecycle)
        held = {} if unchanged else self._current(meta.id)
        if held:
            self._note(
                meta,
                [
                    (r.period, r.value)
                    for r in rows
                    if r.realtime_end == OPEN_END
                    and (r.period not in held or held[r.period].value != r.value)
                ],
                today,
            )
        periods = [r.period for r in rows]
        # History starts at the first value: a source may list older periods without one.
        valued = [r.period for r in rows if r.realtime_end == OPEN_END and r.value is not None]
        series.first_period = min(valued or periods, default=None)
        series.last_period = max(periods, default=None)
        series.vintage_rows = len(rows)
        if not unchanged:
            self.session.flush()
            self._apply(meta.id, added, changed, gone)
        self.session.commit()
        log.info(
            "%s: %d rows added, %d corrected, %d withdrawn",
            meta.id,
            len(added),
            len(changed),
            len(gone),
        )
        return len(rows)

    def record_latest(
        self,
        meta: SeriesMeta,
        observations: Iterable[tuple[date, float | None]],
        release_of: Callable[[date], date],
        today: date,
        lifecycle: str = "live",
        since: date | None = None,
    ) -> int:
        """Store a source's current values when it serves no vintages (e.g. the EIA API).

        `lifecycle="staged"` loads a candidate that is timed but never served (rule 38, Part 0).

        A period seen for the first time is dated by its derived release date (never later
        than today, when it is known to be public). A period whose value has changed since the
        last load closes its old row yesterday and opens a new one today, so revisions become
        vintages from the moment they are seen. Returns the number of rows written.

        `since` is the first period asked for, when that is later than the usual start. A load
        that fails the gate raises LoadHeld and changes nothing (rules 41 and 45).
        """
        observations = without_placeholders(meta.id, observations)
        self._drop_placeholders(meta.id)
        if lifecycle == "live":  # a timed candidate is measured, not relied on (rule 2)
            lifecycle = self._admit(meta, dict(observations), today, since)
        series = self._upsert_meta(meta, lifecycle)
        self.session.flush()
        current = self._current(meta.id)
        observations = list(observations)
        if current:
            new = [(p, v) for p, v in observations if p not in current or current[p].value != v]
            self._note(meta, new, today, {p: current[p].value for p, _ in new if p in current})
        written = 0
        for period, value in observations:
            row = current.get(period)
            if row is None:
                start = min(release_of(period), today)
            elif row.value == value:
                continue
            elif row.realtime_start >= today:
                # First seen today and revised again today: one row per period and day, so the
                # value is corrected in place (a second row would repeat the primary key).
                row.value = value
                written += 1
                continue
            else:
                row.realtime_end = today - timedelta(days=1)
                start = today
            self.session.add(
                MacroObservationRow(
                    series_id=meta.id,
                    period=period,
                    realtime_start=start,
                    realtime_end=OPEN_END,
                    value=value,
                )
            )
            written += 1
        self.session.flush()
        first, last, count = self.session.execute(
            select(
                func.min(MacroObservationRow.period),
                func.max(MacroObservationRow.period),
                func.count(),
            ).where(MacroObservationRow.series_id == meta.id)
        ).one()
        series.first_period, series.last_period, series.vintage_rows = first, last, count
        self.session.commit()
        return written

    def ingested_at(self, series_id: str) -> datetime | None:
        """When the series was last loaded (UTC); None when it is not stored."""
        row = self.session.get(MacroSeriesRow, series_id)
        return None if row is None else as_utc(row.ingested_at)

    def lifecycle_of(self, series_id: str) -> str | None:
        """live, retired or staged; None when the series is not stored. An alias is as live as
        the series it reads."""
        alias = ALIAS_BY_ID.get(series_id)
        row = self.session.get(MacroSeriesRow, alias.target if alias else series_id)
        return row.lifecycle if row is not None else None

    def _alias_meta(self, alias: Alias, target: SeriesMeta) -> SeriesMeta:
        """What a member's read of the target looks like: its own id and country, no canonical
        code of its own (the pair is read, not stored), and a title that says whose rate it is."""
        return replace(
            target,
            id=alias.id,
            country=alias.country,
            title=f"{target.title} (the euro area's rate, read by {alias.country})",
            canonical_code=None,
        )

    def _alias_summaries(self) -> list["SeriesSummary"]:
        """The aliases whose target is a live series, as the member would see them."""
        live = {s.meta.id: s for s in self.list_series()}
        out = []
        for alias in ALIASES:
            target = live.get(alias.target)
            if target is None:
                continue
            first = (
                max(target.first_period, alias.effective_from)
                if target.first_period
                else alias.effective_from
            )
            out.append(
                SeriesSummary(
                    meta=self._alias_meta(alias, target.meta),
                    ingested_at=target.ingested_at,
                    first_period=first,
                    last_period=target.last_period,
                    vintage_rows=target.vintage_rows,
                )
            )
        return out

    def _current(self, series_id: str) -> dict[date, MacroObservationRow]:
        rows = self.session.scalars(
            select(MacroObservationRow).where(
                MacroObservationRow.series_id == series_id,
                MacroObservationRow.realtime_end == OPEN_END,
            )
        )
        return {r.period: r for r in rows}

    def _note(
        self,
        meta: SeriesMeta,
        seen: Sequence[tuple[date, float | None]],
        day: date | None,
        held: dict[date, float | None] | None = None,
    ) -> None:
        from app.stores.taxonomy import land  # the calendar's store imports this one

        now = datetime.now(UTC)
        for period, value in seen:
            land(self.session, meta.id, period, value, day or now.date())
        self.session.add_all(
            ArrivalRow(
                series_id=meta.id,
                period=p,
                value=v,
                source=meta.source,
                first_observed_at=now,
                run=os.environ.get(RUN_ENV) or None,
                before=(held or {}).get(p),
            )
            for p, v in seen
        )

    def _upsert_meta(self, meta: SeriesMeta, lifecycle: str = "live") -> MacroSeriesRow:
        existing = self.session.get(MacroSeriesRow, meta.id)
        series = existing or MacroSeriesRow(id=meta.id, lifecycle=lifecycle)
        series.source = meta.source
        series.title = meta.title
        series.units = meta.units
        series.frequency = meta.frequency
        series.seasonal_adjustment = meta.seasonal_adjustment
        series.country = meta.country
        series.dimension = meta.dimension
        series.cycle = meta.cycle
        series.source_name = meta.source_name
        series.publisher = canonical_publisher(meta.source_name)
        series.release_name = meta.release_name
        series.delay_notice = meta.delay_notice
        series.release_checked = meta.release_checked
        unit = classify(meta.units, meta.country, meta.source)
        series.unit_kind, series.currency = unit.kind, unit.currency
        try:
            series.canonical_code = canonical_code(
                meta.id, meta.country, meta.frequency, meta.seasonal_adjustment
            )
        except TaxonomyError as exc:  # a new source wording: load the data, flag the code
            log.warning("%s has no canonical code: %s", meta.id, exc)
            series.canonical_code = None
        if series.lifecycle != "live":
            # One live series per country and indicator holds the code (a unique index): a staged
            # or retired series never does.
            series.canonical_code = None
        series.pillar = pillar_for(meta.country, meta.id)
        series.scale = scale_of(meta.units)
        series.last_updated = meta.last_updated
        series.ingested_at = datetime.now(UTC)
        self.session.add(series)
        return series

    # --- reads -----------------------------------------------------------------------------

    def last_loaded(self) -> dict[str, datetime]:
        """Per supplier, when any load last brought its data in."""
        rows = self.session.execute(
            select(MacroSeriesRow.source, func.max(MacroSeriesRow.ingested_at)).group_by(
                MacroSeriesRow.source
            )
        )
        return {source: as_utc(when) for source, when in rows if when}

    def list_series(
        self, lifecycles: Collection[str] = ("live",), aliases: bool = False
    ) -> list[SeriesSummary]:
        """The series being served. Retired and staged ones are listed only when asked for, and
        so are the aliases (a read-time view of another series, never stored: app/data/aliases.py);
        only the read paths ask for them."""
        rows = self.session.scalars(
            select(MacroSeriesRow)
            .where(MacroSeriesRow.lifecycle.in_(tuple(lifecycles)))
            .order_by(MacroSeriesRow.country, MacroSeriesRow.dimension, MacroSeriesRow.id)
        )
        listed = [
            SeriesSummary(
                meta=_meta(row),
                ingested_at=as_utc(row.ingested_at),
                first_period=row.first_period,
                last_period=row.last_period,
                vintage_rows=row.vintage_rows or 0,
            )
            for row in rows
        ]
        if aliases and "live" in lifecycles:
            listed += self._alias_summaries()
            listed.sort(key=lambda s: (s.meta.country, s.meta.dimension, s.meta.id))
        return listed

    def analyze(self) -> None:
        """Refresh the planner's statistics after a bulk load, so it picks the right index.

        It holds the database for seconds. A refresh's steps load many at once and queued on it
        until some gave up with "database is locked", so they skip it: the daily check does it."""
        if os.environ.get(DEFER_ENV) == "1":
            return
        self.session.execute(text("ANALYZE macro_observations"))
        self.session.commit()

    def first_releases(
        self, since: date, series_id: str | None = None
    ) -> dict[str, dict[date, date]]:
        """When the source first published each period since `since`, per series (an alias has
        its target's)."""
        query = select(
            MacroObservationRow.series_id,
            MacroObservationRow.period,
            func.min(MacroObservationRow.realtime_start),
        ).where(MacroObservationRow.period >= since)
        if series_id is not None:
            query = query.where(MacroObservationRow.series_id == series_id)
        result: dict[str, dict[date, date]] = {}
        for sid, period, first_release in self.session.execute(
            query.group_by(MacroObservationRow.series_id, MacroObservationRow.period)
        ):
            result.setdefault(sid, {})[period] = first_release
        for alias in ALIASES:
            if alias.target in result and (series_id is None or series_id == alias.id):
                result[alias.id] = {
                    p: r for p, r in result[alias.target].items() if p >= alias.effective_from
                }
        return result

    def last_period(self, series_id: str) -> date | None:
        alias = ALIAS_BY_ID.get(series_id)
        row = self.session.get(MacroSeriesRow, alias.target if alias else series_id)
        return row.last_period if row else None

    def get_series(self, series_id: str) -> SeriesMeta | None:
        alias = ALIAS_BY_ID.get(series_id)
        row = self.session.get(MacroSeriesRow, alias.target if alias else series_id)
        if row is None:
            return None
        return self._alias_meta(alias, _meta(row)) if alias else _meta(row)

    def as_of(
        self,
        series_id: str,
        as_of: date | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> Sequence[Vintage]:
        """The series as it was published on `as_of` (latest values when None). An alias reads
        its target from its first period on."""
        alias = ALIAS_BY_ID.get(series_id)
        if alias is not None:
            series_id = alias.target
            start = max(start, alias.effective_from) if start else alias.effective_from
        query = select(MacroObservationRow).where(MacroObservationRow.series_id == series_id)
        if as_of is None:
            query = query.where(MacroObservationRow.realtime_end == OPEN_END)
        else:
            query = query.where(
                MacroObservationRow.realtime_start <= as_of,
                MacroObservationRow.realtime_end >= as_of,
            )
        if start is not None:
            query = query.where(MacroObservationRow.period >= start)
        if end is not None:
            query = query.where(MacroObservationRow.period <= end)
        rows = self.session.scalars(query.order_by(MacroObservationRow.period))
        return [_vintage(r) for r in rows]

    def latest_values(self, start: date) -> dict[str, list[tuple[date, float | None]]]:
        """Every series' latest values from `start` on, in one query: what `as_of` gives one
        series at a time, and an alias its target's from its first period."""
        table = MacroObservationRow
        rows = self.session.execute(
            select(table.series_id, table.period, table.value)
            .where(table.realtime_end == OPEN_END, table.period >= start)
            .order_by(table.series_id, table.period)
        )
        found: dict[str, list[tuple[date, float | None]]] = defaultdict(list)
        for series_id, period, value in rows:
            found[series_id].append((period, value))
        for alias in ALIASES:
            held = found.get(alias.target, [])
            found[alias.id] = [(p, v) for p, v in held if p >= alias.effective_from]
        return found

    def revisions(self, series_id: str, period: date) -> Sequence[Vintage]:
        """Every published value of one period, first release first."""
        alias = ALIAS_BY_ID.get(series_id)
        if alias is not None:
            if period < alias.effective_from:
                return []
            series_id = alias.target
        rows = self.session.scalars(
            select(MacroObservationRow)
            .where(
                MacroObservationRow.series_id == series_id,
                MacroObservationRow.period == period,
            )
            .order_by(MacroObservationRow.realtime_start)
        )
        return [_vintage(r) for r in rows]


def _vintage(row: MacroObservationRow) -> Vintage:
    return Vintage(
        period=row.period,
        realtime_start=row.realtime_start,
        realtime_end=row.realtime_end,
        value=row.value,
    )
