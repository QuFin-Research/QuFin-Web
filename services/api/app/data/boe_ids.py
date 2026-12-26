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
    frequency: Literal["Monthly", "Daily"]
    title: str
    units: str
    concept: str
    dimension: Literal["growth", "inflation", "labour", "external", "policy"]
    unit_kind: str
    currency: str | None
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]
    release_name: str
    months: int | None = None  # a point on the gilt curve, read from the yield spreadsheets
    adjustment: str = "Seasonally Adjusted"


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
    # The 2-year point of the nominal gilt spot curve (the Database holds only 5, 10 and 20 years):
    # daily from 2 Jan 1979, read from the yield-curve spreadsheets (16 Dec 2026: 2026-12-14 is
    # 4.55 per cent). The same concept as the US and euro-area 2-year yields (rule 18).
    BoeSeries(
        "BOE_GLC_NOM_2Y",
        "GLC nominal spot 24 months",
        "Daily",
        "UK government liability (gilt) nominal spot curve, 2-year maturity",
        "Percent per annum",
        "yield_2y",
        "policy",
        "rate_percent",
        None,
        "leading",
        "The 2-year yield prices the expected policy path ahead of the data.",
        "diff",
        "Bank of England yield curves",
        months=24,
        adjustment="Not Seasonally Adjusted",
    ),
    # The 10-year point of the same curve, from the sheet "spot curve" (maturities in years).
    BoeSeries(
        "BOE_GLC_NOM_10Y",
        "GLC nominal spot 10 years",
        "Daily",
        "UK government liability (gilt) nominal spot curve, 10-year maturity",
        "Percent per annum",
        "yield_10y",
        "policy",
        "rate_percent",
        None,
        "leading",
        "Bond yields price expected growth and policy before they show in the data.",
        "diff",
        "Bank of England yield curves",
        months=120,
        adjustment="Not Seasonally Adjusted",
    ),
)
BOE_BY_ID = {s.id: s for s in BOE_SERIES}


def next_business_day(day: date) -> date:
    """A daily curve is published the next business day: erring late (rule 9)."""
    day += timedelta(days=1)
    while day.weekday() > 4:
        day += timedelta(days=1)
    return day


def last_weekday_of_next_month(period: date) -> date:
    """The Bank's monthly money data follow within about five weeks (October on 1 December): dated
    the last weekday of the month after the period, which errs late (rule 9)."""
    first = date(period.year + period.month // 12, period.month % 12 + 1, 1)
    after = date(first.year + first.month // 12, first.month % 12 + 1, 1)
    day = after - timedelta(days=1)
    while day.weekday() > 4:
        day -= timedelta(days=1)
    return day
