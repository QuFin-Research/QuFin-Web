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
    dimension: Literal["policy", "labour", "growth", "housing"]
    cycle: Literal["leading", "coincident", "lagging"]
    unit_kind: str
    currency: str | None
    cycle_reason: str
    release_name: str
    release: tuple[int, int]  # (months after the period's first month, day)
    also: tuple[tuple[str, str], ...] = ()  # a second selection, added period by period
    frequency: Literal["Monthly", "Quarterly"] = "Monthly"
    adjustment: str = "Not Seasonally Adjusted"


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
    SeSeries(
        "SCB_HOUSING_STARTS",
        "TAB4572",
        (("Region", "00"), ("Hustyp", "FLERBO"), ("ContentsCode", "BO0101A4")),
        "Dwellings started, all new buildings",
        "Number",
        "housing_starts",
        "housing",
        "leading",
        "count",
        None,
        "Work on homes starts before the spending that follows it.",
        "SCB New construction of residential buildings",
        (5, 28),
        also=(("Region", "00"), ("Hustyp", "SMÅHUS"), ("ContentsCode", "BO0101A4")),
        frequency="Quarterly",
    ),
    SeSeries(
        "SCB_FACTORY_ORDERS",
        "TAB1710",
        (("Marknad", "TOTALA"), ("SNI2007", "B+C"), ("ContentsCode", "NV0501BA")),
        "New orders in industry, value",
        "Index, 2021=100",
        "factory_orders",
        "growth",
        "leading",
        "index",
        None,
        "Orders arrive before factories produce.",
        "SCB New orders and turnover in industry",
        (2, 15),
    ),
    SeSeries(
        "SCB_PROPERTY_PRICE_RATIO",
        "TAB1155",
        (("ContentsCode", "BO0501M8"),),
        "Price to assessed value, sold apartment and commercial buildings",
        "Ratio",
        "se_property_price_ratio",
        "housing",
        "lagging",
        "ratio",
        None,
        "Property values adjust after rents and borrowing costs have moved.",
        "SCB Real estate prices",
        (5, 28),
        frequency="Quarterly",
    ),
    SeSeries(
        "SCB_OPERATING_SURPLUS",
        "TAB3575",
        (("Sektor", "S11"), ("Transaktionspost", "B2+B3g"), ("ContentsCode", "NR0103DU")),
        "Gross operating surplus of non-financial companies, seasonally adjusted",
        "Millions of national currency units",
        "se_operating_surplus",
        "growth",
        "coincident",
        "amount_currency",
        "SEK",
        "Company earnings move with output.",
        "SCB Quarterly sector accounts",
        (5, 28),
        frequency="Quarterly",
        adjustment="Seasonally Adjusted",
    ),
    SeSeries(
        "SCB_HOUSEHOLD_INCOME",
        "TAB3575",
        (("Sektor", "S14+15"), ("Transaktionspost", "B6g"), ("ContentsCode", "NR0103DU")),
        "Gross disposable income of households, seasonally adjusted",
        "Millions of national currency units",
        "se_household_disposable_income",
        "growth",
        "coincident",
        "amount_currency",
        "SEK",
        "Household income moves with output and jobs.",
        "SCB Quarterly sector accounts",
        (5, 28),
        frequency="Quarterly",
        adjustment="Seasonally Adjusted",
    ),
    SeSeries(
        "SCB_MANUAL_LABOUR_COST",
        "TAB6476",
        (("SNI2007", "B-S"), ("ContentsCode", "000007SX")),
        "Labour cost index, manual workers, private sector",
        "Index",
        "se_manual_labour_cost",
        "labour",
        "lagging",
        "index",
        None,
        "Pay is set by contracts that follow prices and hiring.",
        "SCB Labour cost index",
        (5, 28),
        frequency="Quarterly",
    ),
    SeSeries(
        "SCB_RETAIL_SALES",
        "TAB3948",
        (("SNI2007", "47exkl47.3"), ("ContentsCode", "000006VV")),
        "Retail sales value, fuel left out",
        "Index",
        "retail_food_services_sales",
        "growth",
        "coincident",
        "index",
        None,
        "Households spend as the cycle runs.",
        "SCB Turnover in the service sector",
        (1, 29),
    ),
)
SE_BY_ID = {s.id: s for s in SE_SERIES}
# An older table of the same measure: (table, selection, factor onto the present series). The factor
# is from 1991, the first year both hold (rule 40, point 6). Retail trade without fuel, unadjusted,
# 2005 = 100, 1990 to 2008; read on 29 Dec 2026.
SE_EARLIER: dict[str, tuple[str, tuple[tuple[str, str], ...], float]] = {
    "SCB_RETAIL_SALES": (
        "TAB929",
        (("SNI2002", "52.1-52.6"), ("ContentsCode", "HA0101A1")),
        0.565438,
    ),
}
