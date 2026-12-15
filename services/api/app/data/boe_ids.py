"""Bank of England series (the IADB), each checked on 16 Dec 2026 by reading its title and latest
value from the Database itself. Original producer, Open Government Licence (rule 7)."""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

BOE_COUNTRY = "GB"


@dataclass(frozen=True)
class BoeSeries:
    id: str  # QuFin id: BOE_<code>
    code: str  # the Database series code
    frequency: Literal["Monthly"]
    title: str
    units: str
    concept: str
    dimension: Literal["growth", "inflation", "labour", "external"]
    unit_kind: str
    currency: str | None
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]
    release_name: str


BOE_SERIES: tuple[BoeSeries, ...] = (
    BoeSeries(
        "BOE_LPMAUYN",
        "LPMAUYN",
        "Monthly",
        "M4: monetary financial institutions' sterling M4 liabilities to the private sector, "
        "amounts outstanding, seasonally adjusted",
        "Millions of Pounds",
        "money_supply",
        "growth",
        "amount_currency",
        "GBP",
        "leading",
        "Money growth feeds spending and prices with a delay.",
        "pct",
        "Bank of England Money and Credit",
    ),
)
BOE_BY_ID = {s.id: s for s in BOE_SERIES}


def last_weekday_of_next_month(period: date) -> date:
    """The Bank's monthly money data follow within about five weeks (October on 1 December): dated
    the last weekday of the month after the period, which errs late (rule 9)."""
    first = date(period.year + period.month // 12, period.month % 12 + 1, 1)
    after = date(first.year + first.month // 12, first.month % 12 + 1, 1)
    day = after - timedelta(days=1)
    while day.weekday() > 4:
        day -= timedelta(days=1)
    return day
