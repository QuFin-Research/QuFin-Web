"""Packs of dated numbers on one currency pair or one commodity, like `analyst_pack` for a country.

`uv run python -m app.cli analyst-pack --pair USDJPY` and `--commodity WTI`. Stored values are
printed as they are. What is worked out here is said to be, with the series it comes from: ranges,
rate gaps between two economies, a price spread, and stocks against the same week of earlier years.
"""

from bisect import bisect_right
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.data.fx_ids import FX_RATES
from app.data.market_views import COMMODITY_VIEWS, CommodityView
from app.data.positioning_catalog import BY_SYMBOL, GROUPS
from app.data.price_catalog import PRICE_SERIES
from app.data.taxonomy import COUNTRIES
from app.domain.disclaimers import disclaimer_section
from app.domain.freshness import frequency_code
from app.domain.harmonize import Aggregation, Obs, aggregate
from app.domain.positioning import series as positioning_series
from app.domain.positioning import weekly_change
from app.jobs.analyst_pack import (
    NOT_HELD,
    Line,
    country_lines,
    definition_table,
    late_list,
    number,
    period_name,
    series_lines,
    table,
    value_table,
)
from app.jobs.check_data import cot_status
from app.jobs.coverage_matrix import Cell, build
from app.jobs.gap_workbook import FX_INDICATORS, HOME, read_notes
from app.stores.macro import MacroStore
from app.stores.positioning import PositioningStore

START = date(1990, 1, 1)
RATES = ("Policy rate", "3-month yield", "2-year yield", "10-year yield")
# US yields QuFin works out from the series it holds, instead of storing the same data again
# (rule 16; app/jobs/coverage_matrix.py says the same).
WORKED_OUT: dict[tuple[str, str], tuple[tuple[str, int], ...]] = {
    ("yield_10y", "USA"): (("DFII10", 1), ("T10YIE", 1)),
    ("yield_3m", "USA"): (("DFII10", 1), ("T10YIE", 1), ("T10Y3M", -1)),
}

Points = tuple[tuple[date, float], ...]


@dataclass(frozen=True)
class Pair:
    base: str
    quote: str
    series_id: str

    @property
    def code(self) -> str:
        return self.base + self.quote


PAIRS: dict[str, Pair] = {
    p.code: p
    for p in (
        *(Pair(k[:3], k[3:], v) for k, v in PRICE_SERIES.items() if v.startswith("DEX")),
        *(Pair("USD", f.currency, f.id) for f in FX_RATES),
    )
}


def find_pair(code: str) -> Pair:
    pair = PAIRS.get(code.upper().replace("/", ""))
    if pair is None:
        raise ValueError(f"{code}: QuFin holds no rate for this pair; it has {', '.join(PAIRS)}")
    return pair


def find_commodity(code: str) -> CommodityView:
    view = COMMODITY_VIEWS.get(code.upper())
    if view is None:
        raise ValueError(f"{code}: not a commodity of QuFin; it has {', '.join(COMMODITY_VIEWS)}")
    return view


def economy(currency: str) -> str:
    """The economy a currency is judged by, as an ISO-3 code."""
    if currency in HOME:
        return HOME[currency]
    return next(c.iso3 for c in COUNTRIES if c.currency == currency)


# --- numbers worked out here ------------------------------------------------------------------


def tidy(value: float) -> float:
    """A worked-out figure without the noise of binary fractions."""
    return round(value, 4)


def ranges(points: Points, frequency: str) -> list[tuple[str, str, str, str, str]]:
    """High, low and place of the latest value within one year, five years and all history."""
    last, value = points[-1]
    rows = []
    for name, start in (
        ("1 year", last - timedelta(days=364)),
        ("5 years", last - timedelta(days=364 * 5 + 6)),
        ("all", points[0][0]),
    ):
        window = [p for p in points if p[0] >= start]
        if len(window) < 6 or (name != "all" and points[0][0] > start + timedelta(days=31)):
            continue
        low, high = min(window, key=lambda p: p[1]), max(window, key=lambda p: p[1])
        below = 100 * sum(v < value for _, v in window) / len(window)
        rows.append(
            (
                name,
                f"{number(low[1])} ({period_name(low[0], frequency)})",
                f"{number(high[1])} ({period_name(high[0], frequency)})",
                f"{below:.0f}%",
                f"{len(window)} from {period_name(window[0][0], frequency)}",
            )
        )
    return rows


def combine(parts: Sequence[tuple[Mapping[date, float], int]]) -> Points:
    """The parts added or subtracted, on the days every one of them has."""
    days = set.intersection(*(set(p) for p, _ in parts)) if parts else set()
    return tuple((d, tidy(sum(sign * p[d] for p, sign in parts))) for d in sorted(days))


_NAMES = {"D": "daily", "M": "monthly"}


def matched(
    a: Points, a_freq: str, b: Points, b_freq: str, month_end: bool = False
) -> tuple[Points, Points, str]:
    """Both series on the periods they share, at the slower one's frequency (rule 23): daily data
    become the mean of each finished month, or its last value where the other side is that."""
    codes = frequency_code(a_freq), frequency_code(b_freq)
    if codes[0] != codes[1]:
        if set(codes) != {"D", "M"}:
            return (), (), ""
        a, b = (
            _monthly(p, month_end) if c == "D" else p for p, c in ((a, codes[0]), (b, codes[1]))
        )
    left, right = dict(a), dict(b)
    days = sorted(set(left) & set(right))
    basis = _NAMES.get("M" if "M" in codes else codes[0], "")
    if codes[0] != codes[1]:
        basis = "monthly, daily side " + ("at month end" if month_end else "averaged")
    return tuple((d, left[d]) for d in days), tuple((d, right[d]) for d in days), basis


def _monthly(points: Points, month_end: bool) -> Points:
    how: Aggregation = "end" if month_end else "mean"
    found = aggregate([Obs(d, v) for d, v in points], "daily", "monthly", how)
    return tuple((o.period, o.value) for o in found)


def earlier(points: Points, days: int) -> tuple[date, float] | None:
    """The last point at least `days` before the latest, if it is no more than ten days older."""
    limit = points[-1][0] - timedelta(days=days)
    i = bisect_right([d for d, _ in points], limit)
    found = points[i - 1] if i else None
    return found if found and limit - found[0] <= timedelta(days=10) else None


def months_back(points: Points, months: int) -> tuple[date, float] | None:
    last = points[-1][0]
    y, m = divmod(last.year * 12 + last.month - 1 - months, 12)
    wanted = date(y, m + 1, 1)
    return next((p for p in points if p[0] == wanted), None)


def same_week(points: Points, years: int = 5) -> list[tuple[date, float]]:
    """The reports nearest the latest one's week in each of the last `years` years."""
    last = points[-1][0]
    found = []
    for back in range(1, years + 1):
        wanted = last - timedelta(days=round(365.25 * back))
        near = min(points, key=lambda p: abs(p[0] - wanted))
        if abs(near[0] - wanted) <= timedelta(days=4):
            found.append(near)
    return found


# --- shared sections --------------------------------------------------------------------------


def _header(title: str, today: date, about: str) -> list[str]:
    return [
        f"# {title}",
        "",
        f"Built {today.isoformat()} from the QuFin database. {about}",
        "",
        "How to read it: stored values are exactly as stored, in the unit shown. Changes are "
        "QuFin's own: 1m, 3m and 1y, or q/q and y/y for quarterly data; a 3m or q/q percent change "
        "is at a yearly rate, and daily and weekly data compare four-week averages. Sections "
        "marked “worked out” are calculated here from the series named on the line.",
        "",
    ]


def _full(session: Session, series_id: str) -> Points:
    seen = MacroStore(session).as_of(series_id, start=START)
    return tuple((v.period, v.value) for v in seen if v.value is not None)


def _ranges(session: Session, lines: Iterable[Line]) -> list[str]:
    rows: list[tuple[str, ...]] = []
    for line in lines:
        meta = line.series.meta
        points = _full(session, meta.id)
        if points:
            found = ranges(points, meta.frequency)
            rows += [(f"`{meta.id}`", *row) for row in found]
    labels = ("Series", "Window", "Low", "High", "Share of values below the latest", "Values")
    return ["## Where the price stands (worked out)", "", *table(labels, rows), ""]


def _positions(session: Session, symbol: str, today: date) -> list[str]:
    out = ["## Futures positions", ""]
    contract = BY_SYMBOL.get(symbol)
    reports = PositioningStore(session).positions(contract, today) if contract else []
    if contract is None or not reports:
        return [*out, f"{NOT_HELD}.", ""]
    points = positioning_series(contract, reports)
    last = points[-1]
    year = next(
        (p for p in reversed(points) if p.report_date <= last.report_date - timedelta(days=364)),
        None,
    )
    fresh = cot_status(reports, today).freshness
    series_id = f"`CFTC_{contract.code}`"
    rows = [
        ("Net position", number(last.net), "contracts"),
        ("Change over about a week", _maybe(weekly_change(points)), "contracts"),
        ("Net position a year earlier", _maybe(year.net if year else None), "contracts"),
        ("Net position as a share of open interest", number(last.net_pct_oi), "percent"),
        ("Place within its three-year range", _maybe(last.cot_index), "0 lowest, 100 highest"),
        ("Open interest", number(last.open_interest), "contracts"),
    ]
    if last.asset_manager_net is not None:
        rows.append(("Asset managers' net position", number(last.asset_manager_net), "contracts"))
    direction = (
        f"The future is quoted the other way round, so the sign is turned: a positive net position "
        f"is long {symbol}."
        if contract.sign < 0
        else f"A positive net position is long {symbol}."
    )
    state = "on time" if fresh.usable else f"LATE: {fresh.reason}"
    out += [
        f"{reports[-1].market_name}. {GROUPS[contract.report]}. Positions on "
        f"{last.report_date.isoformat()}, public on {last.release_date.isoformat()}, {state}. "
        f"{direction}",
        "",
        *([f"Caution: {contract.caveat}", ""] if contract.caveat else []),
        *table(("Measure", "Series", "Value", "Unit"), ((a, series_id, b, c) for a, b, c in rows)),
        "",
    ]
    return out


def _maybe(value: float | None) -> str:
    return "none" if value is None else number(value)


def _closing(lines: Sequence[Line], missing: Sequence[str]) -> list[str]:
    return [
        "## Late or not to be used",
        "",
        *late_list(lines),
        "",
        f"## Not held: the answer is “{NOT_HELD}”",
        "",
        *([f"- {m}" for m in missing] or ["None."]),
        "",
        "## What each series is",
        "",
        *definition_table(lines),
    ]


# --- a currency pair --------------------------------------------------------------------------


@dataclass(frozen=True)
class Rate:
    """One economy's interest rate at one maturity, stored or worked out."""

    ids: tuple[str, ...]
    frequency: str
    points: Points
    usable: bool
    month_end: bool  # a monthly figure that is the month's last value


def _rate(
    session: Session,
    cells: Mapping[tuple[str, str], Cell],
    key: tuple[str, str],
    lines: Mapping[str, Line],
) -> Rate | None:
    parts = WORKED_OUT.get(key)
    if parts is None:
        cell = cells.get(key)
        if cell is None or cell.series_id not in lines:
            return None
        parts = ((cell.series_id, 1),)
    if any(i not in lines for i, _ in parts):
        return None
    points = combine([(dict(_full(session, i)), sign) for i, sign in parts])
    first = lines[parts[0][0]]
    title = first.series.meta.title.lower()
    end = "end of month" in title or "month-end" in title
    usable = all(lines[i].fresh.usable for i, _ in parts)
    return Rate(tuple(i for i, _ in parts), first.series.meta.frequency, points, usable, end)


def _gap_row(name: str, base: Rate | None, quote: Rate | None) -> tuple[str, ...] | None:
    if base is None or quote is None:
        return None
    left, right, basis = matched(
        base.points,
        base.frequency,
        quote.points,
        quote.frequency,
        base.month_end or quote.month_end,
    )
    if not left:
        return None
    gaps: Points = tuple((d, tidy(a - b)) for (d, a), (_, b) in zip(left, right, strict=True))
    monthly = basis.startswith("monthly")
    frequency = "Monthly" if monthly else base.frequency
    back = (
        (months_back(gaps, 3), months_back(gaps, 12))
        if monthly
        else (earlier(gaps, 91), earlier(gaps, 364))
    )

    def at(point: tuple[date, float] | None) -> str:
        return f"{number(point[1])} ({period_name(point[0], frequency)})" if point else "none"

    return (
        name,
        " and ".join(f"`{i}`" for i in (*base.ids, *quote.ids)),
        number(tidy(left[-1][1])),
        number(tidy(right[-1][1])),
        at(gaps[-1]),
        at(back[0]),
        at(back[1]),
        basis + ("" if base.usable and quote.usable else "; a side is LATE"),
    )


def pair_pack(session: Session, pair: Pair, today: date) -> str:
    every = build(session, today)
    concepts = {k: label for label, keys in FX_INDICATORS for k in keys}
    order = [label for label, _ in FX_INDICATORS]
    sides = {side: economy(side) for side in (pair.base, pair.quote)}
    grid = {(c.concept_key, c.iso3): c for c in every if c.iso3 in sides.values()}
    held: dict[str, list[Line]] = {}
    missing: list[str] = []
    for side, iso3 in sides.items():
        cells = [c for c in grid.values() if c.iso3 == iso3 and c.concept_key in concepts]
        found = country_lines(session, cells, today)
        label = {c.series_id: concepts[c.concept_key] for c in cells}
        held[side] = sorted(found, key=lambda x: order.index(label[x.series.meta.id]))
        have = {label[x.series.meta.id] for x in found}
        have |= {concepts[k] for k, place in WORKED_OUT if place == iso3}
        missing += [f"{side}: {name}" for name in order if name not in have]
    parts = [i for key, made in WORKED_OUT.items() if key[1] in sides.values() for i, _ in made]
    extra = series_lines(session, [(i, "", "") for i in dict.fromkeys(parts)], today)
    price = series_lines(session, [(pair.series_id, "Exchange rate", "")], today)
    lines = [*price, *(x for found in held.values() for x in found), *extra]
    by_id = {x.series.meta.id: x for x in lines}
    keys = dict(FX_INDICATORS)
    rows, no_gap = [], []
    for name in RATES:
        sides_rates = [
            _rate(session, grid, (keys[name][0], iso3), by_id) for iso3 in sides.values()
        ]
        row = _gap_row(name, *sides_rates)
        rows += [row] if row else []
        no_gap += [] if row else [name]
    out = _header(
        f"Analyst pack: {pair.base}/{pair.quote}",
        today,
        f"The rate is {pair.quote} per {pair.base}: when it rises, {pair.base} gains against "
        f"{pair.quote}. {pair.base} is judged by {sides[pair.base]}, {pair.quote} by "
        f"{sides[pair.quote]}.",
    )
    out += ["## Exchange rate", "", *value_table(price), "", *_ranges(session, price)]
    gap = f"{pair.base} minus {pair.quote}"
    labels = ("Rate", "Series", pair.base, pair.quote, gap, "3 months earlier", "1 year earlier")
    out += [
        "## Interest rate gaps (worked out)",
        "",
        "In percentage points, on the latest period both sides have. The two sides can be defined "
        "differently: see the last table. A policy move after the period shown is not in the gap. "
        "Of the monthly policy rates, the US one is the month's average and the BIS ones are the "
        "month's last value.",
        "",
        *table((*labels, "Basis"), rows),
        "",
        *([f"No gap can be worked out for: {', '.join(no_gap)}.", ""] if no_gap else []),
    ]
    out += _positions(session, pair.code, today)
    for side, found in held.items():
        out += [f"## {side}: {sides[side]}", "", *value_table(found), ""]
    if extra:
        out += ["## Parts of the worked-out US yields", "", *value_table(extra), ""]
    out += _closing(lines, missing)
    text = "\n".join(out) + "\n"
    return text + disclaimer_section(text)


# --- a commodity ------------------------------------------------------------------------------


def commodity_pack(session: Session, view: CommodityView, today: date) -> str:
    grid = {(c.concept_key, c.iso3): c for c in build(session, today)}
    cells = [grid[d] for d in view.drivers]

    def read(ids: Iterable[str]) -> list[Line]:
        return series_lines(session, [(i, "", "") for i in ids], today)

    prices, balance = read((view.price, *view.others)), read(view.balance)
    drivers = country_lines(session, cells, today)
    by_id = {x.series.meta.id: x for x in (*prices, *balance)}
    out = _header(
        f"Analyst pack: {view.name} ({view.code})",
        today,
        f"The headline price is `{view.price}`.",
    )
    out += ["## Prices", "", *value_table(prices), "", *_ranges(session, prices)]
    rows: list[tuple[str, ...]] = []
    for a, b in view.spreads:
        if a not in by_id or b not in by_id:
            continue
        gaps = combine([(dict(_full(session, a)), 1), (dict(_full(session, b)), -1)])
        back = [earlier(gaps, n) for n in (0, 91, 364)]
        shown = [f"{number(p[1])} ({p[0].isoformat()})" if p else "none" for p in back]
        rows.append((f"`{a}` minus `{b}`", *shown, by_id[a].series.meta.units))
    if rows:
        labels = ("Spread", "Latest", "3 months earlier", "1 year earlier", "Unit")
        out += ["## Price spread (worked out)", "", *table(labels, rows), ""]
    if balance:
        out += ["## Supply, demand and stocks", "", *value_table(balance), ""]
    weeks: list[tuple[str, ...]] = []
    for series_id in (i for i in view.seasonal if i in by_id):
        points = _full(session, series_id)
        past = same_week(points)
        if len(past) < 5:
            continue
        mean = sum(v for _, v in past) / len(past)
        last = points[-1]
        weeks.append(
            (
                f"`{series_id}`",
                f"{number(last[1])} ({last[0].isoformat()})",
                number(tidy(mean)),
                number(min(v for _, v in past)),
                number(max(v for _, v in past)),
                f"{number(tidy(last[1] - mean))} ({100 * (last[1] / mean - 1):.1f}%)",
                by_id[series_id].series.meta.units,
            )
        )
    if weeks:
        heads = ("Series", "Latest", "Five-year mean", "Low", "High", "Latest minus mean", "Unit")
        out += [
            "## Stocks against the same week of the last five years (worked out)",
            "",
            *table(heads, weeks),
            "",
        ]
    out += _positions(session, view.positions, today)
    out += ["## Often watched beside it", "", *value_table(drivers), ""]
    missing = [
        n.subject for n in read_notes() if n.list == "commodities" and n.subject in view.gaps
    ]
    if not view.positions and "Trader positions in copper and crops" not in missing:
        missing.append("Futures positions")
    if not balance:
        missing.append(f"Supply, demand and stocks of {view.name.lower()}")
    out += _closing([*prices, *balance, *drivers], list(dict.fromkeys(missing)))
    text = "\n".join(out) + "\n"
    return text + disclaimer_section(text)
