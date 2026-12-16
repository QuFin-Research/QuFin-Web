"""Japan MLIT Real Estate Price Index (original producer, Public Data License 1.0, rule 7)."""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

MLIT_COUNTRY = "JP"


@dataclass(frozen=True)
class MlitSeries:
    id: str
    kind: Literal["residential", "commercial"]
    frequency: Literal["Monthly", "Quarterly"]
    title: str
    concept: str
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    release_name: str


_REASON = "Property is the most rate-sensitive asset, so its prices turn before the economy."
MLIT_SERIES: tuple[MlitSeries, ...] = (
    MlitSeries(
        "MLIT_RPPI_JP",
        "residential",
        "Monthly",
        "Japan Residential Property Price Index, national, not seasonally adjusted",
        "residential_property_prices",
        "leading",
        _REASON,
        "MLIT Real Estate Price Index",
    ),
    MlitSeries(
        "MLIT_CPPI_JP",
        "commercial",
        "Quarterly",
        "Japan Commercial Property Price Index, national, not seasonally adjusted",
        "commercial_property_prices",
        "leading",
        _REASON,
        "MLIT Real Estate Price Index",
    ),
)
MLIT_BY_ID = {s.id: s for s in MLIT_SERIES}
UNITS = "Index, 2010=100"
DIMENSION = "housing"


# The Ministry delayed its releases in 2026 and published May to August (and the first two
# quarters) together on 11 Dec 2026 (notice on its index page, read 16 Dec 2026); it plans to
# return to month-end releases. These periods are dated the day they appeared.
LATE_RELEASE = date(2026, 12, 11)
_LATE_MONTHS = {date(2026, m, 1) for m in (5, 6, 7, 8)}
_LATE_QUARTERS = {date(2026, 1, 1), date(2026, 4, 1)}


def release(period: date) -> date:
    """A month is published at the end of the second month after it (April on 30 June)."""
    if period in _LATE_MONTHS:
        return LATE_RELEASE
    return _month_end(period.year, period.month + 2)


def quarter_release(period: date) -> date:
    """A quarter (dated at its first month) is published with its last month, two months on:
    the first quarter (January to March) on 31 May."""
    if period in _LATE_QUARTERS:
        return LATE_RELEASE
    return _month_end(period.year, period.month + 2 + 2)


def _month_end(year: int, month: int) -> date:
    year, month = year + (month - 1) // 12, (month - 1) % 12 + 1
    nxt = date(year + month // 12, month % 12 + 1, 1)
    day = nxt - timedelta(days=1)
    while day.weekday() > 4:
        day += timedelta(days=1)
    return day
