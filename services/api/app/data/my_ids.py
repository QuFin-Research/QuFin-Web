"""Malaysian series from the Department of Statistics, on data.gov.my (read 29 Dec 2026).

The portal gives no release dates, so each month is dated after the Department's usual day: late,
never early (rule 9).
"""

from dataclasses import dataclass
from typing import Literal

MY_COUNTRY = "MY"
MY_PUBLISHER = "Department of Statistics Malaysia"


@dataclass(frozen=True)
class MySeries:
    id: str
    table: str
    field: str
    where: tuple[tuple[str, str], ...]  # the rows to read
    title: str
    units: str
    adjustment: str
    concept: str
    dimension: Literal["growth", "inflation"]
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    release_name: str
    release: tuple[int, int]  # (months after the period's first month, day)
    frequency: Literal["Monthly", "Quarterly"] = "Monthly"
    unit_kind: str = "index"
    currency: str | None = None


MY_SERIES: tuple[MySeries, ...] = (
    MySeries(
        "DOSM_LEADING_INDEX",
        "economic_indicators",
        "leading",
        (),
        "Leading index",
        "Index",
        "Seasonally Adjusted",
        "leading_index",
        "growth",
        "leading",
        "It is built from parts that turn before output does.",
        "DOSM Malaysian Economic Indicators",
        (2, 28),
    ),
    MySeries(
        "DOSM_PPI",
        "ppi",
        "index",
        (("series", "abs"),),
        "Producer price index, local production",
        "Index",
        "Not Seasonally Adjusted",
        "producer_prices",
        "inflation",
        "leading",
        "Producer prices feed through to consumer prices.",
        "DOSM Producer Price Index",
        (1, 30),
    ),
    MySeries(
        "DOSM_IPI",
        "ipi",
        "index_sa",
        (("series", "abs"),),
        "Industrial production index, seasonally adjusted",
        "Index",
        "Seasonally Adjusted",
        "industrial_production",
        "growth",
        "coincident",
        "Factory, mine and power output moves with the cycle.",
        "DOSM Industrial Production Index",
        (2, 15),
    ),
    MySeries(
        "DOSM_CORE_CPI",
        "cpi_core",
        "index",
        (("division", "overall"),),
        "Core consumer price index",
        "Index",
        "Not Seasonally Adjusted",
        "core_consumer_prices",
        "inflation",
        "lagging",
        "Core prices follow wages and demand with a lag.",
        "DOSM Consumer Price Index",
        (1, 28),
    ),
    MySeries(
        "DOSM_MANUFACTURING_PRICES",
        "ppi_1d",
        "index",
        (("series", "abs"), ("section", "C")),
        "Producer price index, manufacturing",
        "Index",
        "Not Seasonally Adjusted",
        "industrial_producer_prices",
        "inflation",
        "leading",
        "Factory prices feed through to consumer prices.",
        "DOSM Producer Price Index",
        (1, 30),
    ),
    MySeries(
        "DOSM_REAL_CONSUMPTION",
        "gdp_qtr_real_sa_demand",
        "value",
        (("series", "abs"), ("type", "e1")),
        "Private final consumption expenditure, constant prices, seasonally adjusted",
        "Millions of national currency units, constant prices",
        "Seasonally Adjusted",
        "real_consumer_spending",
        "growth",
        "coincident",
        "Households spend as the cycle runs.",
        "DOSM Gross Domestic Product",
        (5, 20),
        "Quarterly",
        "amount_currency",
        "MYR",
    ),
)
MY_BY_ID = {s.id: s for s in MY_SERIES}
