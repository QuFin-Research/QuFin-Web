"""What admins and data scientists see: coverage, and whether the scorecard is kept current."""

from collections import Counter, defaultdict
from collections.abc import Mapping
from datetime import UTC, date, datetime, timedelta
from typing import Literal
from weakref import WeakKeyDictionary

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.data.indicator_concepts import SERIES_CONCEPTS
from app.data.licences import licence_reason
from app.data.macro_catalog import BY_ID
from app.data.match_quality import HISTORY_NOTES, OPEN_DECISIONS, PROXY_FOR
from app.data.scorecard_catalog import SCORED
from app.domain.intake import IntakeRecord, load_records
from app.jobs import coverage_matrix
from app.jobs.check_data import LAG_WINDOW, DataCheck, check_macro, macro_status
from app.jobs.coverage_matrix import Cell
from app.jobs.gap_workbook import main_economies
from app.jobs.source_health import source_health
from app.schemas.admin import (
    CountryGap,
    CoverageHeadline,
    CoverageSummary,
    HistoryLimit,
    IndicatorGap,
    JobRun,
    LateSeries,
    ProxySeries,
    ScorecardStatus,
    SourceHealthRow,
)
from app.stores.macro import MacroSeriesRow, MacroStore

TIMINGS: tuple[Literal["leading", "coincident", "lagging"], ...] = (
    "leading",
    "coincident",
    "lagging",
)
NO_DATA_AFTER = timedelta(days=7)  # no series loaded for this long means the backend is not running


def coverage_headline(session: Session, cells: list[Cell]) -> CoverageHeadline:
    counts = Counter(c.status for c in cells if c.scope == "global")
    applicable, have = counts.total(), counts["HAVE"]
    # Read once: asking for the held series one by one took most of the time of a status check.
    metas = {s.meta.id: s.meta for s in MacroStore(session).list_series(aliases=True)}
    pending = 0
    for c in cells:
        if c.scope == "global" and c.status == "HAVE":
            sm = metas.get(c.series_id)
            if sm and licence_reason(c.series_id, sm.publisher, sm.source_name):
                pending += 1
    short = {c.iso3 for c in cells if c.scope == "global" and c.status == "GAP"}
    return CoverageHeadline(
        countries=len({c.iso3 for c in cells}),
        countries_with_gaps=len(short),
        applicable=applicable,
        have=have,
        unusable=counts["OVERDUE"] + counts["NOT_LOADED"],
        gap=counts["GAP"],
        not_published=counts["NOT_APPLICABLE"],
        coverage_pct=round(100 * have / applicable, 1) if applicable else 0,
        licence_pending=pending,
        licensed_coverage_pct=round(100 * (have - pending) / applicable, 1) if applicable else 0,
    )


def indicator_gaps(cells: list[Cell]) -> list[IndicatorGap]:
    """Every indicator that can exist for every country, the most missing first."""
    timings: dict[str, Counter[str]] = defaultdict(Counter)
    for (_country, series_id), concept in SERIES_CONCEPTS.items():
        if series_id in BY_ID:
            timings[concept][str(BY_ID[series_id].cycle)] += 1
    grouped: dict[str, list[Cell]] = defaultdict(list)
    for c in cells:
        if c.scope == "global":
            grouped[c.concept_key].append(c)
    rows = []
    for concept, group in grouped.items():
        counts = Counter(c.status for c in group)
        rows.append(
            IndicatorGap(
                concept=concept,
                indicator=group[0].indicator,
                timing=max(TIMINGS, key=lambda t: timings[concept][t]),
                topic=Counter(c.pillar for c in group).most_common(1)[0][0],
                have=counts["HAVE"],
                unusable=counts["OVERDUE"] + counts["NOT_LOADED"],
                gap=counts["GAP"],
            )
        )
    return sorted(rows, key=lambda r: (-r.gap, r.concept))


def country_gaps(cells: list[Cell]) -> list[CountryGap]:
    """Every country with what it lacks, the most missing first."""
    main = main_economies()
    grouped: dict[str, list[Cell]] = defaultdict(list)
    for c in cells:
        if c.scope == "global":
            grouped[c.iso3].append(c)
    rows = []
    for iso3, group in grouped.items():
        lists: dict[str, list[str]] = defaultdict(list)
        for c in group:
            lists[c.status].append(c.concept_key)
        late = lists["OVERDUE"] + lists["NOT_LOADED"]
        rows.append(
            CountryGap(
                iso3=iso3,
                country=group[0].country,
                main=iso3 in main,
                have=len(lists["HAVE"]),
                unusable=len(late),
                gap=len(lists["GAP"]),
                missing=lists["GAP"],
                late=late,
                not_published=lists["NOT_APPLICABLE"],
            )
        )
    return sorted(rows, key=lambda r: (-r.gap, r.country))


def _reason_open(series_id: str, records: Mapping[str, IntakeRecord]) -> bool:
    record = records.get(series_id)
    return bool(record and "OPEN" in record.late_reason) or "Open:" in HISTORY_NOTES.get(
        series_id, ""
    )


def late_series(checks: list[DataCheck], cells: list[Cell]) -> list[LateSeries]:
    """Every series that is not usable today, with the reason, by source."""
    known = {c.series_id: c for c in cells if c.series_id and not c.through}
    late = []
    for check in checks:
        freshness = check.status.freshness
        if freshness.status == "ok":
            continue
        cell = known.get(check.id)
        late.append(
            LateSeries(
                series_id=check.id,
                source=check.source,
                country=cell.country if cell else BY_ID[check.id].country,
                indicator=cell.indicator if cell else "",
                status=freshness.status,
                last_period=str(check.last_period or ""),
                reason=freshness.reason,
            )
        )
    return sorted(late, key=lambda s: (s.source, s.country, s.series_id))


# One matrix per database: every page asks for it, and it changes only when a series does.
_CELLS: WeakKeyDictionary = WeakKeyDictionary()


def cells_of(session: Session, today: date) -> list[coverage_matrix.Cell]:
    """The coverage matrix, worked out again only after a load or a change of what is served."""
    stamp = (
        today,
        *tuple(
            session.execute(
                select(
                    MacroSeriesRow.lifecycle, func.count(), func.max(MacroSeriesRow.ingested_at)
                ).group_by(MacroSeriesRow.lifecycle)
            ).tuples()
        ),
    )
    held = _CELLS.get(session.get_bind())
    if held is None or held[0] != stamp:
        held = _CELLS[session.get_bind()] = (stamp, coverage_matrix.build(session, today))
    return held[1]


def coverage_summary(session: Session, today: date, now: datetime | None = None) -> CoverageSummary:
    cells = cells_of(session, today)
    checks = check_macro(session, today, compare_values=False)
    names = {c.concept_key: c.indicator for c in cells}
    indicators = indicator_gaps(cells)
    records = load_records()
    held = [c for c in cells if c.match_quality in ("WEAK_PROXY", "CLOSE_PROXY")]
    proxies = [
        ProxySeries(
            iso3=c.iso3,
            country=c.country,
            indicator=names[c.through or c.concept_key],
            stands_for=c.indicator
            if c.through
            else names.get(PROXY_FOR.get(c.series_id, ("", ""))[1], ""),
            series_id=c.series_id,
            quality="WEAK_PROXY" if c.match_quality == "WEAK_PROXY" else "CLOSE_PROXY",
            reason=c.match_note,
        )
        for c in sorted(
            held, key=lambda c: (c.match_quality != "WEAK_PROXY", c.country, c.series_id)
        )
    ]
    limits = [
        HistoryLimit(
            iso3=c.iso3,
            country=c.country,
            indicator=c.indicator,
            series_id=c.series_id,
            first_period=c.first_period,
            last_period=c.last_period,
            reason=HISTORY_NOTES.get(c.series_id, ""),
            reason_open=_reason_open(c.series_id, records),
            open_decision=OPEN_DECISIONS.get(c.series_id, ""),
        )
        for c in sorted(cells, key=lambda c: (c.country, c.series_id))
        if (c.series_id in HISTORY_NOTES or c.series_id in OPEN_DECISIONS)
        and c.status in ("HAVE", "OVERDUE")
        and not c.through
    ]
    return CoverageSummary(
        generated_at=now or datetime.now(UTC),
        headline=coverage_headline(session, cells),
        global_indicators=len(indicators),
        by_indicator=indicators,
        by_country=country_gaps(cells),
        proxies=proxies,
        history_limits=limits,
        source_health=[SourceHealthRow(**vars(h)) for h in source_health(session, today, checks)],
        late_series=late_series(checks, cells),
    )


def scorecard_status(
    session: Session, today: date, last_run: JobRun | None, now: datetime | None = None
) -> ScorecardStatus:
    """`updated`: every scored indicator is current. `partial`: some are overdue, so the
    scorecard still publishes but with lower confidence (the score is never filled). `stale`:
    most are overdue, or nothing has been loaded for a week."""
    now = now or datetime.now(UTC)
    store = MacroStore(session)
    releases = store.first_releases(today - LAG_WINDOW)
    stored = store.list_series()
    scored = [s for s in stored if s.meta.id in SCORED and s.meta.id in BY_ID]
    overdue, latest = [], None
    for s in scored:
        fresh = macro_status(s.meta, s.last_period, releases.get(s.meta.id, {}), today).freshness
        if not fresh.usable:
            overdue.append(s.meta.id)
        if s.last_period and (latest is None or s.last_period > latest):
            latest = s.last_period
    loaded = max((s.ingested_at for s in stored), default=None)
    usable = len(scored) - len(overdue)
    if not scored:
        state, reason = "stale", "No scored indicator is stored: load the data first."
    elif loaded is not None and now - loaded > NO_DATA_AFTER:
        state = "stale"
        reason = f"No data has been loaded for {(now - loaded).days} days."
    elif not overdue:
        state, reason = "updated", f"All {len(scored)} scored indicators are current."
    elif usable * 2 >= len(scored):
        state = "partial"
        reason = (
            f"{len(overdue)} of {len(scored)} scored indicators are overdue; they are left out "
            "and the scorecard's confidence is lower."
        )
    else:
        state = "stale"
        reason = f"{len(overdue)} of {len(scored)} scored indicators are overdue."
    if last_run is not None and last_run.status in ("failed", "interrupted"):
        reason += f" The last refresh {last_run.status}."
    return ScorecardStatus(
        state=state,  # type: ignore[arg-type]
        reason=reason,
        latest_period=latest,
        scored_series=len(scored),
        usable_series=usable,
        overdue_series=sorted(overdue),
        data_loaded_at=loaded,
    )
