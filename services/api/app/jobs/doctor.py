"""QuFin Doctor: fast, deterministic health checks of the macro database, with safe repairs (N).

`uv run python -m app.cli doctor` reports; `--fix` makes only the repairs of rule 36, none of which
puts a number in the database that the source did not publish:

- rows that belong to no series (orphaned vintages) are deleted;
- rows whose value is not finite, or whose vintage dates are reversed (start after end), are
  deleted, so the next ingest fetches a clean value from the source;
- canonical codes that no longer match a series' frequency or adjustment are re-derived (a label
  computed from stored fields, never a data value).

A destructive repair first copies the database to `<name>.doctor-<timestamp>.db` and the report
says what was done. Everything else is only flagged, because choosing the right series, the right
source or the right date is a decision for a person: duplicate country-indicator pairs (rule 16),
overlapping vintage dates, series the catalog no longer lists (removed on purpose with
`prune-stale`), series missing or frozen upstream (quarantine means taking it out of the catalog,
with the reason recorded), and countries that have no data yet.
"""

import shutil
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from itertools import groupby
from pathlib import Path
from typing import Literal

from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.data.bis_ids import NOT_PUBLISHED_FOR, PUBLISHED_FOR
from app.data.country_sources import COUNTRY_SOURCES, portal_label
from app.data.defects import DEFECTS
from app.data.indicator_concepts import CONCEPTS, SERIES_CONCEPTS
from app.data.macro_catalog import BY_ID
from app.data.placeholder_zeros import ZEROS_KEPT
from app.data.publisher_schedules import late_note
from app.data.taxonomy import COUNTRIES, COUNTRY_BY_ISO2, TaxonomyError, canonical_code
from app.data.withdrawn_values import ACCEPTED
from app.domain import contract
from app.domain.harmonize import adjustment_tag
from app.domain.intake import (
    DEFAULT_START,
    KNOWN_JUMPS,
    load_known_holes,
    load_records,
    missing_periods,
)
from app.domain.jumps import jumps
from app.jobs import intake_check
from app.jobs.check_data import LAG_WINDOW, macro_status
from app.jobs.ingest_fred import replaced_series, stale_series
from app.jobs.publish import waiting
from app.stores.db import as_utc
from app.stores.held_loads import HeartbeatRow, HeldLoadStore
from app.stores.macro import MacroStore

FEW_WITHDRAWN = 20  # in one go; single holidays are taken back often
EXPECTED_COUNTRIES = 87  # the QuFin Country List (85, Rule 34) plus Chile and Colombia
SILENT_AFTER = timedelta(hours=36)  # a scheduled job that has not run for this long has stopped
Level = Literal["error", "warning"]


@dataclass(frozen=True)
class Finding:
    check: str
    level: Level
    subject: str
    detail: str
    fixed: bool = False


@dataclass(frozen=True)
class DoctorReport:
    findings: list[Finding]
    backup: Path | None

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.findings if f.level == "error" and not f.fixed]

    @property
    def warnings(self) -> list[Finding]:
        return [f for f in self.findings if f.level == "warning" and not f.fixed]


WIDELY_HELD = 8  # an indicator held by this many countries is one a country should have


@dataclass(frozen=True)
class Gap:
    """A country-indicator pair with no stored series, and where tier 3 says to look (Rule 37)."""

    iso3: str
    country: str
    concept: str
    indicator: str
    portal: str
    registered: date | None


def unpopulated_pairs(session: Session) -> list[Gap]:
    """Every country that lacks a widely held indicator, with its registered national portal."""
    held: dict[str, set[str]] = defaultdict(set)
    for s in MacroStore(session).list_series():
        concept = SERIES_CONCEPTS.get((s.meta.country, s.meta.id))
        if concept:
            held[concept].add(s.meta.country)
    wide = sorted(c for c, countries in held.items() if len(countries) >= WIDELY_HELD)
    gaps = []
    for place in COUNTRIES:
        for concept in wide:
            if place.iso2 in held[concept]:
                continue
            if place.iso2 not in PUBLISHED_FOR.get(concept, {place.iso2}):
                continue  # its producer publishes the indicator for other economies only
            if place.iso2 in NOT_PUBLISHED_FOR.get(concept, ()):
                continue
            entry = COUNTRY_SOURCES.get(place.iso3)
            gaps.append(
                Gap(
                    place.iso3,
                    place.name,
                    concept,
                    CONCEPTS[concept].name if concept in CONCEPTS else concept,
                    portal_label(place.iso3),
                    entry.registered if entry else None,
                )
            )
    return gaps


def format_gaps(gaps: Sequence[Gap]) -> str:
    if not gaps:
        return "doctor: no unpopulated country-indicator pairs"
    lines = [
        "country                  indicator                                 tier 3 portal to try"
    ]
    for g in gaps:
        lines.append(f"{g.country:<24} {g.indicator:<41} {g.portal}")
    lines.append(
        f"doctor: {len(gaps)} unpopulated pairs (indicators held by {WIDELY_HELD}+ countries)"
    )
    return "\n".join(lines)


def backup_database(session: Session, now: datetime | None = None) -> Path | None:
    """Copy a file-based SQLite database next to itself; None for any other database."""
    url = make_url(str(session.get_bind().engine.url))
    if url.get_backend_name() != "sqlite" or not url.database or url.database == ":memory:":
        return None
    source = Path(url.database)
    stamp = (now or datetime.now(UTC)).strftime("%Y%m%d-%H%M%S")
    target = source.with_name(f"{source.stem}.doctor-{stamp}.db")
    session.commit()  # release locks so the copy is whole
    shutil.copyfile(source, target)
    return target


def _scalar(session: Session, sql: str) -> int:
    return int(session.execute(text(sql)).scalar() or 0)


class _Run:
    def __init__(self, session: Session, today: date, fix: bool, quick: bool) -> None:
        self.session, self.today, self.fix, self.quick = session, today, fix, quick
        self.findings: list[Finding] = []
        self.backup: Path | None = None

    def add(self, check: str, level: Level, subject: str, detail: str, fixed: bool = False) -> None:
        self.findings.append(Finding(check, level, subject, detail, fixed))

    def _backup_once(self) -> None:
        if self.backup is None:
            self.backup = backup_database(self.session)

    # --- checks ------------------------------------------------------------------------------

    def orphans(self) -> None:
        n = _scalar(
            self.session,
            "SELECT COUNT(*) FROM macro_observations o "
            "WHERE NOT EXISTS (SELECT 1 FROM macro_series s WHERE s.id = o.series_id)",
        )
        if not n:
            return
        if self.fix:
            self._backup_once()
            self.session.execute(
                text(
                    "DELETE FROM macro_observations WHERE NOT EXISTS "
                    "(SELECT 1 FROM macro_series s WHERE s.id = macro_observations.series_id)"
                )
            )
            self.session.commit()
        self.add("orphaned vintages", "error", "macro_observations", f"{n} rows", self.fix)

    def corrupt_values(self) -> None:
        n = _scalar(
            self.session,
            "SELECT COUNT(*) FROM macro_observations WHERE value > 1e300 OR value < -1e300",
        )
        if not n:
            return
        if self.fix:
            self._backup_once()
            self.session.execute(
                text("DELETE FROM macro_observations WHERE value > 1e300 OR value < -1e300")
            )
            self.session.commit()
        self.add("non-finite values", "error", "macro_observations", f"{n} rows", self.fix)

    def date_order(self) -> None:
        reversed_ = _scalar(
            self.session,
            "SELECT COUNT(*) FROM macro_observations WHERE realtime_start > realtime_end",
        )
        if reversed_:
            if self.fix:
                self._backup_once()
                self.session.execute(
                    text("DELETE FROM macro_observations WHERE realtime_start > realtime_end")
                )
                self.session.commit()
            self.add(
                "vintage dates",
                "error",
                "macro_observations",
                f"{reversed_} rows start after they end",
                self.fix,
            )
        if self.quick:
            return
        overlap = _scalar(
            self.session,
            "SELECT COUNT(*) FROM (SELECT realtime_start AS s, "
            "LAG(realtime_end) OVER (PARTITION BY series_id, period ORDER BY realtime_start) AS e "
            "FROM macro_observations) WHERE e IS NOT NULL AND s <= e",
        )
        if overlap:
            self.add(
                "vintage dates",
                "error",
                "macro_observations",
                f"{overlap} vintages overlap the one before them (one period, two values at once)",
            )

    def adjustment_tags(self) -> None:
        store = MacroStore(self.session)
        stale = []
        for s in store.list_series():
            meta = s.meta
            if not meta.seasonal_adjustment.strip():
                self.add("SA/NSA tag", "error", meta.id, "no seasonal adjustment stated")
                continue
            try:
                expected = canonical_code(
                    meta.id, meta.country, meta.frequency, meta.seasonal_adjustment
                )
            except TaxonomyError as exc:
                self.add("canonical code", "error", meta.id, str(exc))
                continue
            if expected is not None and expected != meta.canonical_code:
                stale.append(meta.id)
            if (
                adjustment_tag(meta.seasonal_adjustment) == "OTHER"
                and meta.canonical_code
                and meta.canonical_code.endswith((".SA", ".NSA"))
            ):
                self.add(
                    "SA/NSA tag",
                    "error",
                    meta.id,
                    f"{meta.seasonal_adjustment!r} is neither SA nor NSA but the code says so",
                )
        if stale:
            if self.fix:
                from app.jobs.sync_taxonomy import sync

                sync(self.session)
                self.session.commit()
            self.add(
                "canonical code",
                "error",
                ", ".join(stale[:5]) + (" ..." if len(stale) > 5 else ""),
                f"{len(stale)} codes differ from the series' frequency or adjustment",
                self.fix,
            )

    def duplicates(self) -> None:
        stored = {s.meta.id: s.meta for s in MacroStore(self.session).list_series()}
        seen: dict[tuple[str, str], list[str]] = defaultdict(list)
        for series_id, meta in stored.items():
            concept = SERIES_CONCEPTS.get((meta.country, series_id))
            if concept:
                seen[(meta.country, concept)].append(series_id)
        for (country, concept), ids in sorted(seen.items()):
            if len(ids) > 1:
                sources = ", ".join(f"{i} ({stored[i].source})" for i in ids)
                self.add("duplicate indicator", "error", f"{country} {concept}", sources)

    def catalog(self) -> None:
        store = MacroStore(self.session)
        stored = {s.meta.id for s in store.list_series()}
        replaced = replaced_series(self.session)
        for old, new in sorted(replaced.items()):
            self.add(
                "replaced series",
                "warning",
                old,
                f"{new} serves its pair: compare the two and retire it, do not delete it (rule 16)",
            )
        extra = sorted(i for i in stale_series(store) if i not in replaced)
        if extra:
            self.add(
                "stale series",
                "warning",
                ", ".join(extra),
                "stored but not in the catalog: review, then remove with `prune-stale --yes`",
            )
        staged = waiting(self.session)
        if staged:
            self.add(
                "waiting in staging",
                "warning",
                ", ".join(staged),
                "loaded, not served: complete the intake record, then `publish`",
            )
        missing = sorted(set(BY_ID) - stored - set(staged))
        if missing:
            self.add(
                "missing series",
                "error",
                ", ".join(missing[:6]) + (" ..." if len(missing) > 6 else ""),
                f"{len(missing)} catalog series have never been ingested",
            )

    def contract_rules(self) -> None:
        """Rules 41 to 43 (rule 36 g, i): reported in phase one, failing in phase two."""
        found = {
            "41": contract.coverage_defects(self.session),
            "42": contract.break_defects(self.session),
            "43": contract.remediation_defects(self.session),
        }
        for rule, defects in found.items():
            if not defects:
                continue
            level: Level = "error" if contract.enforced(rule) else "warning"
            by_kind: dict[str, list[str]] = defaultdict(list)
            for d in defects:
                kind = d.detail.split(";")[0] if rule == "42" else d.detail.split(",")[0]
                by_kind[kind.split(" from ")[0].split(" to ")[0]].append(d.series_id)
            for kind, ids in sorted(by_kind.items()):
                phase = "enforced" if level == "error" else "phase one, report only"
                self.add(
                    f"rule{rule}",
                    level,
                    f"{len(ids)} series ({phase})",
                    f"{kind}: " + ", ".join(sorted(ids)),
                )

    def intake_gate(self) -> None:
        """Rule 45 (rule 36 j): the intake record of every new series, against the files and the
        stored series. Always an error: Appendix D does not apply."""
        for p in intake_check.static_problems() + intake_check.stored_problems(self.session):
            self.add("rule45", "error", p.series_id, p.detail)

    def held_loads(self) -> None:
        """Rule 41: a load that failed its checks waits for the owner; the old data still serves."""
        for row in HeldLoadStore(self.session).open():
            self.add("held load", "error", row.series_id, f"held {row.held_on}: {row.detail}")

    def schedule(self) -> None:
        """Each scheduled job leaves a heartbeat; a job that has gone quiet is reported by the
        others. A database no scheduler serves (a test, a fresh copy) has none."""
        for beat in self.session.scalars(select(HeartbeatRow)):
            silent = datetime.now(UTC) - as_utc(beat.last_at)
            if silent > SILENT_AFTER:
                hours = silent.total_seconds() / 3600
                self.add("schedule", "error", beat.job, f"has not run for {hours:.0f} hours")

    def defect_records(self) -> None:
        """Rule 44: a governance failure is not closed until its detector exists."""
        open_ones = [d for d in DEFECTS if d.status == "open"]
        for d in open_ones:
            self.add("rule44", "warning", d.id, f"{d.failure} ({d.series}); needs {d.detector[8:]}")

    def frozen(self) -> None:
        store = MacroStore(self.session)
        releases = store.first_releases(self.today - LAG_WINDOW)
        for s in store.list_series():
            if s.meta.id not in BY_ID:
                continue
            status = macro_status(s.meta, s.last_period, releases.get(s.meta.id, {}), self.today)
            if not status.freshness.usable:
                self.add(
                    "frozen or overdue",
                    "error",
                    s.meta.id,
                    status.freshness.reason
                    if late_note(s.meta.id, s.last_period)
                    else f"{status.freshness.reason}; if the source has stopped, quarantine it: "
                    "take it out of the catalog with the reason recorded",
                )

    def gaps(self) -> None:
        pairs = unpopulated_pairs(self.session)
        if pairs:
            countries = len({g.iso3 for g in pairs})
            self.add(
                "unpopulated pairs",
                "warning",
                f"{len(pairs)} pairs in {countries} countries",
                "tiers 1 and 2 hold no series; doctor --gaps lists each with its tier 3 portal",
            )

    def holes(self) -> None:
        """Periods missing inside any live series that are not already known (rule 40.4). A
        history note or an intake record explains the holes it was written for, not later ones."""
        rows = self.session.execute(
            text(
                "SELECT s.id, s.frequency, o.period, o.value "
                "FROM macro_series s JOIN macro_observations o ON o.series_id = s.id "
                "WHERE s.lifecycle = 'live' AND o.realtime_end = '9999-12-31' "
                "AND o.value IS NOT NULL ORDER BY s.id, o.period"
            )
        )
        known, recorded = load_known_holes(self.today), load_records()
        looked_at = load_known_holes(self.today, KNOWN_JUMPS)
        listed = load_known_holes(date.min)  # with those past their review date
        for (series_id, frequency), found in groupby(rows, key=lambda r: (r[0], r[1])):
            points = [(date.fromisoformat(str(r[2])[:10]), float(r[3])) for r in found]
            periods = [p for p, _ in points]
            self._jumps(series_id, points, looked_at.get(series_id, set()))
            gone = missing_periods(periods, frequency.split(",")[0])
            new = [p for p in gone if p not in known.get(series_id, ())]
            record = recorded.get(series_id)
            # A record written since the list was, counting every hole the series has.
            if (
                record is not None
                and series_id not in listed
                and all(p >= DEFAULT_START for p in gone)
                and len(gone) <= int(record.missing_periods or 0)
            ):
                continue
            if new:
                self.add(
                    "unexplained hole",
                    "error",
                    series_id,
                    f"{len(new)} missing, not listed as known or due for review, "
                    f"the latest at {new[-1]}",
                )

    def _jumps(self, series_id: str, points: list[tuple[date, float]], seen: set[date]) -> None:
        new = [p for p in jumps(points) if p not in seen]
        if new:
            self.add(
                "jump",
                "warning",
                series_id,
                f"a change far beyond any before, at {new[-1]}; check the figure, then list it "
                "in docs/known-jumps.csv",
            )

    def withdrawn(self) -> None:
        """Values the source blanked inside a series' history, not yet looked at (rule 44)."""
        rows = self.session.execute(
            text(
                "SELECT s.id, COUNT(*), MIN(b.period), MAX(b.period), b.realtime_start "
                "FROM macro_series s "
                "JOIN macro_observations b ON b.series_id = s.id AND b.value IS NULL "
                "AND b.realtime_end = '9999-12-31' AND b.period > s.first_period "
                "WHERE s.lifecycle = 'live' AND EXISTS (SELECT 1 FROM macro_observations a "
                "WHERE a.series_id = b.series_id AND a.period = b.period "
                "AND a.realtime_start < b.realtime_start AND a.value IS NOT NULL) "
                "GROUP BY s.id, b.realtime_start"
            )
        ).all()
        for series_id, count, first, last, seen in rows:
            if count <= FEW_WITHDRAWN or series_id in ACCEPTED:
                continue
            self.add(
                "values withdrawn",
                "error",
                series_id,
                f"the source blanked {count} values it had published, {first} to {last}, on "
                f"{seen}: compare with the producer (app/data/withdrawn_values.py)",
            )

    def zeros(self) -> None:
        """Series that open with zeros, or are mostly zeros, and were never checked: a publisher's
        0 may mean "no figure" (rule 12)."""
        rows = self.session.execute(
            text(
                "SELECT o.series_id, COUNT(*), SUM(o.value = 0), "
                "MIN(CASE WHEN o.value <> 0 THEN o.period END) "
                "FROM macro_observations o JOIN macro_series s ON s.id = o.series_id "
                "WHERE s.lifecycle = 'live' AND o.realtime_end = '9999-12-31' "
                "AND o.value IS NOT NULL GROUP BY o.series_id HAVING SUM(o.value = 0) > 3"
            )
        ).all()
        for series_id, count, zero, first_figure in rows:
            leading = self.session.execute(
                text(
                    "SELECT COUNT(*) FROM macro_observations WHERE series_id = :s "
                    "AND realtime_end = '9999-12-31' AND value = 0 AND period < :p"
                ),
                {"s": series_id, "p": first_figure or "9999-12-31"},
            ).scalar_one()
            if series_id in ZEROS_KEPT or (zero < 0.2 * count and leading < 4):
                continue
            self.add(
                "unexplained zeros",
                "error",
                series_id,
                f"{zero} of {count} values are 0, {leading} at the start: real, or no figure?",
            )

    def countries(self) -> None:
        if len(COUNTRIES) != EXPECTED_COUNTRIES:
            self.add(
                "country taxonomy",
                "error",
                "COUNTRIES",
                f"{len(COUNTRIES)} countries; the QuFin Country List has {EXPECTED_COUNTRIES}",
            )
        have = {s.meta.country for s in MacroStore(self.session).list_series()}
        empty = [c.name for c in COUNTRIES if c.iso2 not in have]
        if empty:
            self.add(
                "country data",
                "warning",
                f"{len(empty)} countries",
                "no stored series: " + ", ".join(empty),
            )
        unknown = sorted(c for c in have if c not in COUNTRY_BY_ISO2)
        if unknown:
            self.add("country taxonomy", "error", ", ".join(unknown), "series of unknown countries")


CHECKS: Sequence[str] = (
    "orphans",
    "corrupt_values",
    "date_order",
    "adjustment_tags",
    "duplicates",
    "catalog",
    "frozen",
    "holes",
    "withdrawn",
    "zeros",
    "countries",
    "gaps",
    "contract_rules",
    "intake_gate",
    "held_loads",
    "schedule",
    "defect_records",
)


def run(
    session: Session,
    today: date,
    *,
    fix: bool = False,
    quick: bool = False,
    on_backup: Callable[[Path], None] | None = None,
) -> DoctorReport:
    """All checks; `quick` skips the one that scans every vintage pair (for after an ingest)."""
    doctor = _Run(session, today, fix, quick)
    for name in CHECKS:
        getattr(doctor, name)()
    if doctor.backup and on_backup:
        on_backup(doctor.backup)
    return DoctorReport(doctor.findings, doctor.backup)


def format_report(report: DoctorReport) -> str:
    if not report.findings:
        return "doctor: the database is healthy"
    lines = ["check                  level    subject / detail"]
    for f in report.findings:
        mark = "FIXED" if f.fixed else f.level.upper()
        lines.append(f"{f.check:<22} {mark:<8} {f.subject}: {f.detail}")
    lines.append(
        f"doctor: {len(report.errors)} errors, {len(report.warnings)} warnings"
        + (f"; backup {report.backup}" if report.backup else "")
    )
    return "\n".join(lines)
