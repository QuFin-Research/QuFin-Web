"""Japan series from e-Stat (original producer: the Statistics Bureau, Ministry of Internal
Affairs and Communications; terms read 16 Dec 2026 allow commercial use with the source cited)."""

from dataclasses import dataclass
from typing import Literal

ESTAT_COUNTRY = "JP"


@dataclass(frozen=True)
class EstatSeries:
    id: str
    table: str  # e-Stat statsDataId
    filters: tuple[tuple[str, str], ...]
    title: str
    units: str
    concept: str
    dimension: Literal["inflation"]
    unit_kind: str
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]
    release_name: str
    adjustment: str = "Not Seasonally Adjusted"


ESTAT_SERIES: tuple[EstatSeries, ...] = (
    # 2025-base Consumer Price Index, All Japan, "All items, less fresh food and energy" (the
    # closest Japanese definition of core: food and energy excluded, as in the US series), the
    # change over the year. The table holds the linked history from 1970.
    EstatSeries(
        "ESTAT_CPI_CORE_JP",
        "0004052037",
        (("cdTab", "3"), ("cdCat01", "0178"), ("cdArea", "00000")),
        "Consumer price index, all Japan: all items less fresh food and energy, annual change",
        "Percent change over the year",
        "core_consumer_prices",
        "inflation",
        "rate_percent",
        "lagging",
        "Prices follow activity with a lag.",
        "diff",
        "Statistics Bureau Consumer Price Index",
    ),
)
ESTAT_BY_ID = {s.id: s for s in ESTAT_SERIES}
