"""Swedish series from Statistics Sweden's own database (read 29 Dec 2026).

The ECB's copies of the two loan stocks are in euro, so the krona's rate moves them; these are in
kronor. October 2026 loans came out on 26 November, so a month is dated the first weekday of the
second month after it; the labour survey of November came out on 18 December. Dates are late, never
early (rule 9).
"""

from dataclasses import dataclass
from typing import Literal

SE_COUNTRY = "SE"
SCB_PUBLISHER = "Statistics Sweden"
_REASON = "Lending follows output and confirms the cycle after it has turned."


@dataclass(frozen=True)
class SeSeries:
    id: str
    table: str
    select: tuple[tuple[str, str], ...]
    title: str
    units: str
    concept: str
    dimension: Literal["policy", "labour", "growth"]
    cycle: Literal["leading", "lagging"]
    unit_kind: str
    currency: str | None
    cycle_reason: str
    release_name: str
    release: tuple[int, int]  # (months after the month, day)


def _loans(series_id: str, sector: str, title: str, concept: str) -> SeSeries:
    return SeSeries(
        series_id,
        "TAB6619",
        (("Motpartssektor", sector), ("ContentsCode", "0000082W")),
        title,
        "Millions of national currency units",
        concept,
        "policy",
        "lagging",
        "amount_currency",
        "SEK",
        _REASON,
        "SCB Financial market statistics",
        (2, 1),
    )


SE_SERIES: tuple[SeSeries, ...] = (
    _loans("SCB_BUSINESS_LOANS", "5", "Bank loans to companies, end of month", "business_loans"),
    _loans(
        "SCB_CONSUMER_CREDIT", "2", "Bank loans to households for consumption", "consumer_credit"
    ),
    SeSeries(
        "SCB_UNEMPLOYMENT_DURATION",
        "TAB2907",
        (("Kon", "1+2"), ("Alder", "tot15-74"), ("ContentsCode", "AM0401B0")),
        "Average weeks unemployed, ages 15 to 74",
        "Weeks",
        "unemployment_duration",
        "labour",
        "lagging",
        "other",
        None,
        "Spells lengthen well after a downturn starts and shorten late.",
        "SCB Labour force survey",
        (2, 1),
    ),
    SeSeries(
        "SCB_CAR_REGISTRATIONS",
        "TAB1277",
        (("Fordonsslag", "PERS"), ("Bestand", "NYREG"), ("ContentsCode", "TK1001A1")),
        "New passenger cars registered",
        "Number",
        "auto_dealer_sales",
        "growth",
        "leading",
        "count",
        None,
        "Cars are the first big purchase households put off.",
        "SCB Registered vehicles",
        (2, 1),
    ),
)
SE_BY_ID = {s.id: s for s in SE_SERIES}
