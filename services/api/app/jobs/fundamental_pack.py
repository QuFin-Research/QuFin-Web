"""The fundamental pack: one economy's growth, public finances, external accounts and reserves.

`uv run python -m app.cli analyst-pack --fundamental JPN`. Stored values are printed as they are,
the latest and the same period of each of the last ten years, so a trend can be read without
anything being added up. What is worked out here is said to be: how many months of imports the
reserves cover, and the place among economies measured by the same publisher in the same unit.
"""

import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from sqlalchemy.orm import Session

from app.data.taxonomy import Country
from app.domain.disclaimers import disclaimer_section
from app.domain.freshness import frequency_code
from app.jobs.analyst_pack import (
    HELD,
    NOT_HELD,
    Line,
    country_lines,
    definition_table,
    late_list,
    number,
    period_name,
    table,
    value_table,
)
from app.jobs.coverage_matrix import Cell, build
from app.stores.macro import MacroStore, SeriesMeta
from app.stores.replay import ReplayStore

SECTIONS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "Growth and jobs",
        (
            *("real_gdp", "real_consumer_spending", "industrial_production"),
            *("retail_trade_volume", "unemployment_rate", "employment"),
        ),
    ),
    ("Prices and rates", ("consumer_prices", "core_consumer_prices", "policy_rate", "yield_10y")),
    (
        "Public finances",
        (
            *("budget_balance", "budget_balance_to_gdp"),
            *("government_debt_to_gdp", "government_credit_to_gdp"),
            *("government_debt_outstanding", "government_debt_securities"),
            *("government_interest_expense", "government_debt_average_rate"),
        ),
    ),
    (
        "External balance",
        (
            *("current_account_to_gdp", "current_account", "trade_balance"),
            *("merchandise_trade_balance", "goods_exports", "goods_imports", "services_balance"),
            *("services_exports", "services_imports", "primary_income_balance"),
            *("secondary_income_balance", "capital_account_balance"),
        ),
    ),
    (
        "External position and reserves",
        (
            *("net_international_investment_position", "external_assets", "external_liabilities"),
            *("international_debt_securities", "usd_credit_to_non_banks", "fx_reserves"),
            "real_effective_exchange_rate",
        ),
    ),
)
# Ratios and rates that can be set side by side when publisher, unit and frequency agree (rule 23).
RANKED = (
    "budget_balance_to_gdp",
    "current_account_to_gdp",
    "government_credit_to_gdp",
    "government_debt_to_gdp",
    "unemployment_rate",
)
FEWEST_PEERS = 8
YEARS = 10


@dataclass(frozen=True)
class Place:
    value: float
    period: date
    rank: int  # 1 is the highest value
    of: int
    median: float
    low: float
    high: float


def held_id(section: str) -> str:
    """The id a brief names when it says how much of a part is held."""
    return "HELD_" + section.split()[0].upper() + "_" + section.split()[-1].upper()


def same_period(points: dict[date, float], last: date, years: int = YEARS) -> list[tuple[int, str]]:
    """The value of the latest period and of the same period in each earlier year."""
    out = []
    for back in range(years, -1, -1):
        day = date(last.year - back, last.month, 1)
        value = points.get(day)
        out.append((day.year, "none" if value is None else number(value)))
    return out


def _definition(meta: SeriesMeta) -> tuple[str, str, str, str]:
    return (
        meta.publisher or meta.source,
        meta.units,
        frequency_code(meta.frequency),
        meta.seasonal_adjustment,
    )


def place(store: MacroStore, own: Cell, cells: Sequence[Cell]) -> Place | None:
    """Where the economy stands among those with the same definition, in its own latest period."""
    mine = store.get_series(own.series_id)
    if mine is None or own.iso3 == "EMU":  # its members are in the group already
        return None
    points = {v.period: v.value for v in store.as_of(own.series_id) if v.value is not None}
    if not points:
        return None
    last = max(points)
    values = [points[last]]
    for cell in cells:
        if cell.concept_key != own.concept_key or cell.through or cell.iso3 in (own.iso3, "EMU"):
            continue
        meta = store.get_series(cell.series_id) if cell.status in HELD else None
        if meta is None or _definition(meta) != _definition(mine):
            continue
        found = [v.value for v in store.as_of(cell.series_id, start=last, end=last)]
        values += [v for v in found if v is not None]
    if len(values) < FEWEST_PEERS:
        return None
    return Place(
        value=values[0],
        period=last,
        rank=1 + sum(v > values[0] for v in values),
        of=len(values),
        median=statistics.median(values),
        low=min(values),
        high=max(values),
    )


_DOLLARS = {"u.s. dollars": 1.0, "millions of dollars": 1e6, "millions of us dollars": 1e6}


def in_dollars(units: str) -> float | None:
    """How many dollars one stored unit is, or None when it is not plainly in dollars."""
    return _DOLLARS.get(units.lower().split(",")[0].strip())


def import_cover(store: MacroStore, grid: dict[str, Cell]) -> tuple[str, ...] | None:
    """Reserves over the mean month of goods and services imports in the last four quarters."""
    names = ("fx_reserves", "goods_imports", "services_imports")
    cells = [grid[n] for n in names if n in grid and grid[n].status in HELD]
    if len(cells) < 3:
        return None
    metas = [store.get_series(c.series_id) for c in cells]
    scales = [in_dollars(m.units) if m else None for m in metas]
    codes = [frequency_code(m.frequency) if m else "" for m in metas]
    if None in scales or codes != ["M", "Q", "Q"]:
        return None
    held, goods, services = (
        {v.period: v.value * scale for v in store.as_of(c.series_id) if v.value is not None}
        for c, scale in zip(cells, (s or 0.0 for s in scales), strict=True)
    )
    quarters = sorted(set(goods) & set(services))[-4:]
    if (
        len(quarters) < 4
        or (quarters[-1].year - quarters[0].year) * 12 + (quarters[-1].month - quarters[0].month)
        != 9
    ):
        return None
    monthly = sum(goods[q] + services[q] for q in quarters) / 12
    last = max(held)
    return (
        " and ".join(f"`{c.series_id}`" for c in cells),
        f"{held[last] / monthly:.1f} months",
        f"reserves of {period_name(last, 'Monthly')}, imports of the four quarters to "
        f"{period_name(quarters[-1], 'Quarterly')}",
    )


def fundamental_pack(session: Session, country: Country, today: date) -> str:
    every = build(session, today)
    grid = {c.concept_key: c for c in every if c.iso3 == country.iso3}
    wanted = [k for _, keys in SECTIONS for k in keys]
    lines = country_lines(session, [grid[k] for k in wanted if k in grid], today)
    by_id = {x.series.meta.id: x for x in lines}
    store = ReplayStore(session)

    def held(keys: Sequence[str]) -> list[tuple[str, Line]]:
        ids = [(k, grid[k].series_id) for k in keys if k in grid and grid[k].status in HELD]
        return [(k, by_id[i]) for k, i in ids if i in by_id]

    out = [
        f"# Fundamental pack: {country.name} ({country.iso3})",
        "",
        f"Built {today.isoformat()} from the QuFin database. {len(held(wanted))} of {len(wanted)} "
        "indicators asked for are held; the rest are listed under “Not held”.",
        "",
        "How to read it: values are exactly as stored, in the unit shown. Changes are QuFin's own: "
        "1m, 3m and 1y, or q/q and y/y for quarterly data; a 3m or q/q percent change is at a "
        "yearly rate. Sections marked “worked out” are calculated here from the series named on "
        "the line.",
        "",
        "## What is held, by part",
        "",
        *table(
            ("Part", "Series", "Held", "Asked for"),
            (
                (name, f"`{held_id(name)}`", str(len(held(keys))), str(len(keys)))
                for name, keys in SECTIONS
            ),
        ),
        "",
    ]
    for name, keys in SECTIONS:
        members = [x for _, x in held(keys)]
        out += [f"## {name}", ""]
        out += [*value_table(members), ""] if members else [f"{NOT_HELD}.", ""]
    out += [
        "## The same period of each of the last ten years",
        "",
        "Stored values. The month or quarter is that of the latest value, so seasons match.",
        "",
    ]
    for _, line in held(wanted):
        meta = line.series.meta
        if frequency_code(meta.frequency) not in ("M", "Q", "A"):
            continue
        points = {v.period: v.value for v in store.as_of(meta.id) if v.value is not None}
        if not points:
            continue
        last = max(points)
        years = same_period(points, last)
        season = (
            "" if frequency_code(meta.frequency) == "A" else period_name(last, meta.frequency)[4:]
        )
        shown = "; ".join(f"{year}{season}: {value}" for year, value in years)
        out.append(f"- `{meta.id}` ({line.indicator}, {meta.units}): {shown}")
    ranked = []
    for key in RANKED:
        cell = grid.get(key)
        found = place(store, cell, every) if cell and cell.series_id in by_id else None
        if cell and found:
            meta = by_id[cell.series_id].series.meta
            ranked.append(
                (
                    cell.indicator,
                    f"`{cell.series_id}`",
                    f"{number(found.value)} ({period_name(found.period, meta.frequency)})",
                    f"{found.rank} of {found.of}",
                    number(round(found.median, 4)),
                    f"{number(found.low)} to {number(found.high)}",
                    f"{meta.publisher or meta.source}, {meta.units}",
                )
            )
    if ranked:
        labels = ("Indicator", "Series", "Value", "Place, 1 is highest", "Median", "Range", "Group")
        out += [
            "",
            "## Among economies with the same definition (worked out)",
            "",
            "Only economies QuFin holds from the same publisher, in the same unit, frequency and "
            "adjustment, with a value for the same period. It is not a ranking of the world.",
            "",
            *table(labels, ranked),
        ]
    cover = import_cover(store, grid)
    out += ["", "## Reserves in months of imports (worked out)", ""]
    out += (
        table(("Series", "Cover", "Periods"), [cover])
        if cover
        else ["Not worked out: it needs reserves and quarterly imports, all in dollars."]
    )
    missing = [k for k in wanted if k not in {key for key, _ in held(wanted)}]
    made = {k: grid[k].series_id for k in missing if k in grid and grid[k].status in HELD}
    out += ["", "## Late or not to be used", "", *late_list(lines), ""]
    out += [f"## Not held: the answer is “{NOT_HELD}”", ""]
    out += [
        f"- {grid[k].indicator if k in grid else k.replace('_', ' ').capitalize()}"
        for k in missing
        if k not in made
    ] or ["None."]
    if made:
        out += ["", "## Can be worked out from other series", ""]
        out += [f"- {grid[k].indicator}: {i}" for k, i in made.items()]
    out += ["", "## What each series is", "", *definition_table(lines)]
    text = "\n".join(out) + "\n"
    return text + disclaimer_section(text)
