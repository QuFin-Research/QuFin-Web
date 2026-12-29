"""The analyst pack: what QuFin holds, written down for someone who cannot query the database.

`uv run python -m app.cli analyst-pack --country JPN` writes one economy's series with their latest
values, dates, terms and state, what is late, and what QuFin does not hold. `--coverage` writes the
faults and doubts across every series instead. Both only read: the session refuses any write.

A brief written from a pack is checked with `--check BRIEF --pack PACK`: each number in it must be a
number of the pack, of a series named on the same line. A number from memory fails.
"""

import csv
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy import text as sql
from sqlalchemy.orm import Session

from app.data.aliases import catalog_id
from app.data.commodity_ids import COMMODITY_CAUTIONS
from app.data.contract_records import base_year_breaks
from app.data.credits import short_name
from app.data.licences import licence_reason
from app.data.macro_catalog import BY_ID
from app.data.match_quality import HISTORY_NOTES, match_of
from app.data.series_variants import variant_of
from app.data.taxonomy import COUNTRY_BY_ISO3, Country
from app.domain.changes import change_measures
from app.domain.disclaimers import disclaimer_section
from app.domain.freshness import Freshness, frequency_code
from app.domain.intake import DEFAULT_START, IntakeRecord, load_records, missing_periods
from app.jobs.check_data import LAG_WINDOW, macro_status
from app.jobs.coverage_matrix import Cell, build
from app.stores.held_loads import HeldLoadStore
from app.stores.jobs import BlockStore
from app.stores.macro import MacroSeriesRow, MacroStore, SeriesSummary

ROOT = Path(__file__).resolve().parents[4]
RESEARCH = ROOT / "private" / "research"
STARTS = ROOT / "docs" / "actual-start-dates.csv"
LOOKBACK = timedelta(days=800)  # enough for a change over a year of quarterly data
HELD = ("HAVE", "OVERDUE")
NOT_HELD = "QuFin does not hold this"


@dataclass(frozen=True)
class Line:
    """One held series, ready to print."""

    indicator: str
    pillar: str
    series: SeriesSummary
    fresh: Freshness
    points: tuple[tuple[date, float], ...]  # the recent periods that have a value
    released: date | None


def number(value: float) -> str:
    """The stored value as it is, without rounding or a changed scale, and never as 1.3e+12."""
    text = format(value, ".12g")
    return format(Decimal(text), "f") if "e+" in text else text


def period_name(day: date, frequency: str) -> str:
    code = frequency_code(frequency)
    if code == "A":
        return str(day.year)
    if code == "Q":
        return f"{day.year} Q{(day.month + 2) // 3}"
    return f"{day:%Y-%m}" if code == "M" else day.isoformat()


def _cell(text: str) -> str:
    return " ".join(text.replace("|", "/").split())


def table(labels: Sequence[str], rows: Iterable[Sequence[str]]) -> list[str]:
    out = ["| " + " | ".join(labels) + " |", "|" + "---|" * len(labels)]
    out += ["| " + " | ".join(_cell(c) for c in row) + " |" for row in rows]
    return out


def read_only(session: Session) -> None:
    """From here on the database refuses every write through this session (SQLite, Postgres)."""
    on = session.get_bind().dialect.name == "sqlite"
    session.execute(sql("PRAGMA query_only = ON" if on else "SET TRANSACTION READ ONLY"))


# --- one economy ------------------------------------------------------------------------------


def country_lines(session: Session, cells: Sequence[Cell], today: date) -> list[Line]:
    wanted = [
        (c.series_id, c.indicator, c.pillar) for c in cells if c.status in HELD and not c.through
    ]
    return sorted(series_lines(session, wanted, today), key=lambda x: (x.pillar, x.indicator))


def series_lines(
    session: Session, wanted: Iterable[tuple[str, str, str]], today: date
) -> list[Line]:
    """A line for each (series, indicator, pillar) that is stored, in the order given."""
    store = MacroStore(session)
    stored = {s.meta.id: s for s in store.list_series(aliases=True)}
    releases = store.first_releases(today - LAG_WINDOW)
    lines = []
    for series_id, indicator, pillar in wanted:
        series = stored.get(series_id)
        if series is None:
            continue
        meta = series.meta
        first = releases.get(meta.id, {})
        fresh = macro_status(meta, series.last_period, first, today).freshness
        start = (series.last_period or today) - LOOKBACK
        seen = store.as_of(meta.id, start=start)
        points = tuple((v.period, v.value) for v in seen if v.value is not None)
        released = first.get(points[-1][0]) if points else None
        lines.append(Line(indicator or meta.title, pillar, series, fresh, points, released))
    return lines


def _state(line: Line) -> str:
    if line.fresh.usable:
        return "on time"
    if line.fresh.status == "overdue":
        return f"LATE {line.fresh.days_overdue} days"
    return f"DO NOT USE ({line.fresh.status})"


def _changes(line: Line) -> str:
    meta = line.series.meta
    entry = BY_ID.get(catalog_id(meta.id))
    found = change_measures(
        line.points, meta.frequency, entry.change if entry else "diff", base_year_breaks(meta.id)
    )
    # "pt" is a plain difference, in whatever unit the series has.
    units = {"pt": "in its unit", "% ann.": "% a year"}
    return "; ".join(f"{c.horizon} {number(c.value)} {units.get(c.unit, c.unit)}" for c in found)


def _value_row(line: Line) -> tuple[str, ...]:
    meta = line.series.meta
    last = line.points[-1] if line.points else None
    before = line.points[-2] if len(line.points) > 1 else None

    def at(point: tuple[date, float] | None) -> str:
        return f"{number(point[1])} ({period_name(point[0], meta.frequency)})" if point else "none"

    return (
        line.indicator,
        f"`{meta.id}`",
        at(last),
        at(before),
        _changes(line),
        meta.units,
        line.released.isoformat() if line.released else "",
        _state(line),
    )


def value_table(lines: Iterable[Line]) -> list[str]:
    labels = ("Indicator", "Series", "Latest", "Previous", "Changes", "Unit", "Published", "State")
    return table(labels, map(_value_row, lines))


def late_list(lines: Iterable[Line]) -> list[str]:
    late = [x for x in lines if not x.fresh.usable]
    named = [f"- `{x.series.meta.id}` ({x.indicator}): {_cell(x.fresh.reason)}" for x in late]
    return named or ["None."]


def definition_table(lines: Iterable[Line]) -> list[str]:
    what = (
        (
            f"`{x.series.meta.id}`",
            x.series.meta.title,
            short_name(
                x.series.meta.publisher or x.series.meta.source_name or x.series.meta.source
            ),
            x.series.meta.seasonal_adjustment,
            x.series.first_period.isoformat() if x.series.first_period else "",
            _caution(x),
        )
        for x in lines
    )
    return table(("Series", "Definition", "Publisher", "Adjustment", "First", "Caution"), what)


def _caution(line: Line) -> str:
    meta = line.series.meta
    match = match_of(meta.id)
    parts = []
    variant = variant_of(meta.id, meta.country)
    if variant:  # one name, national definitions (rule 18): the reader is told which
        parts.append(f"measured as: {variant}")
    if match.quality != "DIRECT":
        parts.append(f"{match.quality.replace('_', ' ').lower()}: {match.note}")
    if meta.id in COMMODITY_CAUTIONS:
        parts.append(COMMODITY_CAUTIONS[meta.id])
    if licence_reason(meta.id, meta.publisher, meta.source_name):
        parts.append('tagged "License"')
    return "; ".join(parts)


def country_pack(session: Session, country: Country, today: date) -> str:
    cells = [c for c in build(session, today) if c.iso3 == country.iso3]
    lines = country_lines(session, cells, today)
    late = [line for line in lines if not line.fresh.usable]
    missing = [c for c in cells if c.status in ("GAP", "NOT_LOADED")]
    out = [
        f"# Analyst pack: {country.name} ({country.iso3})",
        "",
        f"Built {today.isoformat()} from the QuFin database. {len(lines)} series held, "
        f"{len(late)} of them late or not to be used, {len(missing)} indicators not held.",
        "",
        "How to read it: values are exactly as stored, in the unit shown. Previous is the period "
        "before the latest. Changes are QuFin's own: 1m, 3m and 1y, or q/q and y/y for quarterly "
        "data; a 3m or q/q percent change is at a yearly rate, and daily and weekly data compare "
        "four-week averages. Published is when the latest period first came out, or when QuFin "
        "first read it.",
        "",
    ]
    groups: dict[str, list[Line]] = defaultdict(list)
    for line in lines:
        groups[line.pillar].append(line)
    for pillar, members in groups.items():
        out += [f"## {pillar.capitalize()}", "", *value_table(members), ""]
    out += ["## Late or not to be used", "", *late_list(lines), ""]
    out += [f"## Not held: the answer is “{NOT_HELD}”", ""]
    out += [f"- {c.indicator}" for c in sorted(missing, key=lambda c: c.indicator)] or ["None."]
    worked_out = [c for c in cells if c.status in HELD and c.series_id.startswith("derived")]
    if worked_out:
        out += ["", "## Can be worked out from series above", ""]
        out += [f"- {c.indicator}: {c.series_id}" for c in worked_out]
    out += ["", "## What each series is", "", *definition_table(lines)]
    text = "\n".join(out) + "\n"
    return text + disclaimer_section(text)


# --- coverage across everything ---------------------------------------------------------------


@dataclass(frozen=True)
class Start:
    series_id: str
    first: date
    verdict: str  # explained, checked, OPEN, NOT DECLARED or NOT EXPLAINED
    recorded: str


_ABOUT_A_HOLE = re.compile(r"(No values?|Only|Every second)\b")


def judge_start(
    first: date, reason: str, declared: date | None, evidence: str, audit: str = ""
) -> tuple[str, str]:
    """What is known about a start after 1990: a written reason (rule 40), or only a check that the
    source offers nothing older (rule 41), or a finding of the start-date audit that nobody has yet
    turned into a declaration, or nothing."""
    if _ABOUT_A_HOLE.match(reason):  # it explains missing periods, not where the series starts
        reason = ""
    if declared is not None and declared < first and not reason:
        return "NOT EXPLAINED", f"the source offers from {declared.isoformat()}"
    if "OPEN" in reason:
        return "OPEN", reason
    if reason:
        return "explained", reason
    if declared is None and audit:
        return "NOT DECLARED", audit
    if declared is None:
        return "NOT EXPLAINED", "no reason and no record of what the source offers"
    return "checked", evidence


def late_starts(
    session: Session, shown: Iterable[str], records: dict[str, IntakeRecord]
) -> list[Start]:
    """Series that begin after 1990 and what is recorded about it."""
    wanted, out = set(shown), []
    with STARTS.open(encoding="utf-8", newline="") as f:
        audit = {r["series_id"]: r for r in csv.DictReader(f)}
    for row in session.scalars(select(MacroSeriesRow).where(MacroSeriesRow.lifecycle == "live")):
        first = row.first_period
        if row.id not in wanted or first is None or first < DEFAULT_START + timedelta(days=366):
            continue
        reason = records[row.id].late_reason if row.id in records else ""
        seen = audit.get(row.id, {})
        offered = row.declared_first
        if offered is None and seen.get("publisher_first"):
            older = date.fromisoformat(seen["publisher_first"])
            offered = older if older < first else None  # a match alone is not a declaration
        verdict, said = judge_start(
            first,
            reason or HISTORY_NOTES.get(row.id, ""),
            offered,
            row.declaration_ref or "no reference",
            seen.get("detail") or seen.get("status", ""),
        )
        out.append(Start(row.id, first, verdict, said))
    return sorted(out, key=lambda x: (x.verdict, x.series_id))


def coverage_pack(
    session: Session, today: date, records: dict[str, IntakeRecord] | None = None
) -> str:
    records = load_records() if records is None else records
    cells = build(session, today)
    store = MacroStore(session)
    releases = store.first_releases(today - LAG_WINDOW)
    shown = {c.series_id: c for c in cells if c.status in HELD}
    series = [s for s in store.list_series() if s.meta.id in shown]
    starts = late_starts(session, [s.meta.id for s in series], records)
    late, holes = [], []
    for s in series:
        meta = s.meta
        fresh = macro_status(meta, s.last_period, releases.get(meta.id, {}), today).freshness
        if not fresh.usable:
            late.append((f"`{meta.id}`", str(fresh.days_overdue), fresh.reason))
        periods = [v.period for v in store.as_of(meta.id) if v.value is not None]
        gone = missing_periods(periods, meta.frequency)
        if gone:
            record = records.get(meta.id)
            why = (record.missing_reason if record else "") or HISTORY_NOTES.get(meta.id, "")
            span = f"{gone[0].isoformat()} to {gone[-1].isoformat()}"
            holes.append((f"`{meta.id}`", str(len(gone)), span, why or "NO REASON RECORDED"))
    doubtful = [x for x in starts if x.verdict not in ("explained", "checked")]
    checked = Counter(x.recorded for x in starts if x.verdict == "checked")
    explained = sum(x.verdict == "explained" for x in starts)
    needed: dict[str, int] = defaultdict(int)
    held: dict[str, int] = defaultdict(int)
    for c in cells:
        needed[c.indicator] += c.status in ("GAP", "NOT_LOADED")
        held[c.indicator] += c.status in HELD
    waiting = [row.series_id for row in HeldLoadStore(session).open()]
    blocked = BlockStore(session).all()
    out = [
        "# Coverage pack",
        "",
        f"Built {today.isoformat()} from the QuFin database. {len(series)} series held for "
        f"{len({c.iso3 for c in cells})} countries.",
        "",
        "## Late or not to be used",
        "",
        *table(("Series", "Days late", "Reason"), late),
        "",
        "## Starts after 1990 that are open or not explained",
        "",
        f"{len(starts)} series start late: {explained} with a written reason, "
        f"{sum(checked.values())} checked only as the first period the source offers (counted "
        f"below), {len(doubtful)} listed here.",
        "",
        *table(
            ("Series", "First period", "Verdict", "What is recorded"),
            ((f"`{x.series_id}`", x.first.isoformat(), x.verdict, x.recorded) for x in doubtful),
        ),
        "",
        "Checked as the first period offered, without the producer's own reason (rule 40):",
        "",
        *table(("Series", "Evidence"), ((str(n), text) for text, n in checked.most_common())),
        "",
        "## Periods missing inside a series",
        "",
        "For daily and weekly series this counts gaps longer than usual; a holiday can be one. The "
        "recorded text may be about the start of the series and not about its gap: read it.",
        "",
        *table(("Series", "Missing", "From, to", "What is recorded"), holes),
        "",
        "## Waiting for the owner",
        "",
        f"Loads held for review: {', '.join(waiting) or 'none'}.",
        f"Suppliers blocked: {', '.join(sorted(blocked)) or 'none'}.",
        "",
        "## Indicators by number of countries still needed",
        "",
        *table(
            ("Indicator", "Countries with it", "Still needed"),
            (
                (name, str(held[name]), str(count))
                for name, count in sorted(needed.items(), key=lambda kv: (-kv[1], kv[0]))
                if count
            ),
        ),
    ]
    return "\n".join(out) + "\n"


# --- checking a brief -------------------------------------------------------------------------

_SERIES = re.compile(r"`([^`\s]+)`")
# Taken out before numbers are read: they are names, dates and ordering, not values.
_NOT_VALUES = re.compile(
    r"`[^`]*`"  # a series id
    r"|\b(?:19|20)\d\d(?:-\d\d(?:-\d\d)?|\s?Q[1-4])?\b(?!\.\d)"  # a year, month, day or quarter
    r"|\bQ[1-4]\b|\bH[12]\b|\b(?:1m|3m|1y)\b"
    r"|\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\b"
    r"|\b\d+-(?:year|month|week|day)s?\b"
    r"|\b(?:three|one|four)-\w+\b"
    r"|\b[Rr]ules? \d+(?:(?:, | and )\d+)*\b"
    r"|^\s*(?:#+\s*)?(?:\*\*)?\d+[.)]\s"  # list numbering
)
_HEADING = re.compile(r"\s*(?:#|\*\*|\d+[.)]\s+\*\*)")
_NUMBER = re.compile(r"(?<![\w.])[-+−–]?\d[\d,]*(?:\.\d+)?")
_SCALES = {"thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12}
_SCALED = re.compile(rf"({_NUMBER.pattern}) ({'|'.join(_SCALES)})\b")
_UNIT = re.compile(rf"\b(?:(\d+) )?({'|'.join(_SCALES)})s?\b", re.IGNORECASE)


@dataclass(frozen=True)
class Unsupported:
    line: int
    number: str
    text: str


def _values(text: str) -> list[float]:
    found = _NUMBER.findall(_NOT_VALUES.sub(" ", text))
    return [float(n.replace(",", "").replace("−", "-").replace("–", "-")) for n in found]


def _row_scale(text: str) -> float:
    """What one unit of a pack row stands for: 1e6 for "Millions of US dollars"."""
    found = _UNIT.search(text)
    return float(found[1] or 1) * _SCALES[found[2].lower()] if found else 1.0


def _supported(shown: str, pack: Iterable[float], scale: float = 1.0) -> bool:
    """Whether a number is one of the pack's, allowing it to be rounded or its sign put in words.
    `scale` is for a brief that says "1.31 trillion": the pack's values are then in full."""
    clean = shown.replace(",", "").lstrip("+-−–")
    places = len(clean.partition(".")[2])
    value, slack = float(clean), 0.5 * 10**-places + 1e-9
    return any(abs(abs(x) / scale - value) <= slack for x in pack)


def check_brief(brief: str, pack: str) -> list[Unsupported]:
    """The numbers of a brief that its pack does not support, or that name no series. Under "What
    would prove it wrong" a number without a series is a level to watch, not a claim."""
    rows: dict[str, list[float]] = defaultdict(list)
    full: dict[str, list[float]] = defaultdict(list)  # the same values with their unit applied
    for text in pack.splitlines():
        values = _values(text)
        for series_id in _SERIES.findall(text):
            rows[series_id] += values
            full[series_id] += [v * _row_scale(text) for v in values]
    problems, watching = [], False
    for n, text in enumerate(brief.splitlines(), 1):
        if _HEADING.match(text):
            watching = "wrong" in text.lower()
        named = _SERIES.findall(text)
        for series_id in named:
            if series_id not in rows and re.search(r"[A-Z0-9]{3}", series_id):
                problems.append(Unsupported(n, series_id, "a series the pack does not have"))
        known = [v for series_id in named for v in rows.get(series_id, [])]
        whole = [v for series_id in named for v in full.get(series_id, [])]
        plain = _NOT_VALUES.sub(" ", text)
        in_full = dict(_SCALED.findall(plain))
        for shown in _NUMBER.findall(plain):
            if not named and watching:
                continue
            word = in_full.get(shown)
            if not (_supported(shown, whole, _SCALES[word]) if word else _supported(shown, known)):
                problems.append(Unsupported(n, shown, text.strip()[:100]))
    return problems


def find_country(code: str) -> Country:
    country = COUNTRY_BY_ISO3.get(code.upper())
    if country is None:
        raise ValueError(f"{code}: not an ISO-3 code of a country QuFin covers")
    return country
