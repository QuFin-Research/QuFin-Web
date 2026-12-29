"""World Trade Organization series: average applied tariffs.

Probed on 29 Dec 2026 (WTO Timeseries API v1) for every economy in the taxonomy (rule 34).

**Tariffs** (TP_A_0010): the simple average of the most-favoured-nation duties a member applies, all
products, with specific duties turned into percentages. Members notify them yearly and some years
are not notified. EU members share one tariff, which the WTO files under the European Union: it is
stored once, for the euro area (rule 16). Economies whose latest year is before 2025 are left out
(rule 1), and so are NOT_LOADED_TARIFFS, which moved by three points or more in a year with no
reason found.
"""

from dataclasses import dataclass
from datetime import date
from typing import Literal

HISTORY_START = date(1990, 1, 1)
EUROPEAN_UNION = "918"

# ISO3 -> (ISO2, WTO reporter code). The WTO uses the UN's numeric codes.
ECONOMIES: dict[str, tuple[str, str]] = {
    "ALB": ("AL", "008"),
    "ARE": ("AE", "784"),
    "ARG": ("AR", "032"),
    "ARM": ("AM", "051"),
    "AUS": ("AU", "036"),
    "BHR": ("BH", "048"),
    "BIH": ("BA", "070"),
    "BLR": ("BY", "112"),
    "BRA": ("BR", "076"),
    "BRN": ("BN", "096"),
    "CAN": ("CA", "124"),
    "CHE": ("CH", "756"),
    "CHL": ("CL", "152"),
    "CHN": ("CN", "156"),
    "COL": ("CO", "170"),
    "EMU": ("EA", EUROPEAN_UNION),
    "GBR": ("GB", "826"),
    "GHA": ("GH", "288"),
    "HKG": ("HK", "344"),
    "IDN": ("ID", "360"),
    "IND": ("IN", "356"),
    "ISL": ("IS", "352"),
    "ISR": ("IL", "376"),
    "JPN": ("JP", "392"),
    "KEN": ("KE", "404"),
    "KHM": ("KH", "116"),
    "KOR": ("KR", "410"),
    "KWT": ("KW", "414"),
    "MDA": ("MD", "498"),
    "MEX": ("MX", "484"),
    "MKD": ("MK", "807"),
    "MNE": ("ME", "893"),
    "MYS": ("MY", "458"),
    "NOR": ("NO", "578"),
    "NZL": ("NZ", "554"),
    "OMN": ("OM", "512"),
    "QAT": ("QA", "634"),
    "RUS": ("RU", "643"),
    "SAU": ("SA", "682"),
    "SGP": ("SG", "702"),
    "SRB": ("RS", "892"),
    "TUR": ("TR", "792"),
    "UKR": ("UA", "804"),
    "USA": ("US", "840"),
    "VEN": ("VE", "862"),
    "ZAF": ("ZA", "710"),
}
TARIFF_ECONOMIES: tuple[str, ...] = (
    "ALB",
    "ARE",
    "ARG",
    "ARM",
    "AUS",
    "BHR",
    "BIH",
    "BLR",
    "BRA",
    "BRN",
    "CAN",
    "CHE",
    "CHL",
    "CHN",
    "EMU",
    "GBR",
    "GHA",
    "HKG",
    "IDN",
    "ISL",
    "ISR",
    "JPN",
    "KEN",
    "KHM",
    "KOR",
    "KWT",
    "MDA",
    "MEX",
    "MKD",
    "MNE",
    "MYS",
    "NOR",
    "NZL",
    "OMN",
    "QAT",
    "RUS",
    "SAU",
    "SGP",
    "SRB",
    "UKR",
    "USA",
    "VEN",
    "ZAF",
)
NOT_LOADED_TARIFFS: tuple[str, ...] = ("COL", "IND", "TUR")


@dataclass(frozen=True)
class WtoIndicator:
    code: str  # WTO indicator code
    key: str  # in the QuFin id: WTO_<key>_<ISO3>
    concept: str
    title: str
    units: str
    unit_kind: str
    frequency: Literal["Annual"]
    adjustment: str
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]
    release: str
    economies: tuple[str, ...]


WTO_INDICATORS: tuple[WtoIndicator, ...] = (
    WtoIndicator(
        "TP_A_0010",
        "TARIFF",
        "average_applied_tariff",
        "Simple average MFN applied tariff - all products",
        "Percent",
        "rate_percent",
        "Annual",
        "Not Seasonally Adjusted",
        "lagging",
        "Governments change tariff schedules after conditions have changed.",
        "diff",
        "Average applied tariffs",
        TARIFF_ECONOMIES,
    ),
)


@dataclass(frozen=True)
class WtoSeries:
    id: str
    iso3: str
    iso2: str
    reporter: str
    indicator: WtoIndicator


WTO_SERIES: tuple[WtoSeries, ...] = tuple(
    WtoSeries(f"WTO_{i.key}_{c}", c, *ECONOMIES[c], i) for i in WTO_INDICATORS for c in i.economies
)
WTO_BY_ID = {s.id: s for s in WTO_SERIES}
