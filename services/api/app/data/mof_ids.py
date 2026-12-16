"""Japan Ministry of Finance series (original producer, Public Data License 1.0, rule 7)."""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

MOF_COUNTRY = "JP"


@dataclass(frozen=True)
class MofSeries:
    id: str
    column: str  # the maturity column of the JGB interest-rate table
    frequency: Literal["Daily"]
    title: str
    units: str
    concept: str
    dimension: Literal["policy"]
    unit_kind: str
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]
    release_name: str


MOF_SERIES: tuple[MofSeries, ...] = (
    MofSeries(
        "MOF_JGB_2Y",
        "2Y",
        "Daily",
        "Japanese government bond benchmark yield, 2-year (interest rate table)",
        "Percent per annum",
        "yield_2y",
        "policy",
        "rate_percent",
        "leading",
        "The 2-year yield prices the expected policy path ahead of the data.",
        "diff",
        "MoF JGB interest rates",
    ),
)
MOF_BY_ID = {s.id: s for s in MOF_SERIES}


def next_business_day(day: date) -> date:
    """The table is updated at the close of the day it shows; dated the next business day (the
    Ministry's Japanese holidays are not tracked, so a holiday errs late, rule 9)."""
    day += timedelta(days=1)
    while day.weekday() > 4:
        day += timedelta(days=1)
    return day
