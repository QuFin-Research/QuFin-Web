"""US Census Bureau economic indicators (rule 38: the publisher itself, for what FRED does not
carry as separate series or carries later).

Each series is one selection of an EITS dataset: (data type, category, seasonally adjusted). The
codes are not described by the API, so each was identified by matching the latest published value
with the FRED series that republishes it (9 Dec 2026, value for value): for example the advance
retail "44X72" is FRED's RSAFS (retail and food services total) and "44000" is RSXFS (without food
services), not the other way round. Where the match is to an advance estimate, the Census figure
is the first print and FRED's the later revision (durable goods orders).

Release names are the titles the Census Bureau's own release schedule uses.
"""

from dataclasses import dataclass
from datetime import date
from typing import Literal

CENSUS_COUNTRY = "US"
CENSUS_HISTORY_START = date(1990, 1, 1)  # rule 33; datasets that start later load from there
CENSUS_PUBLISHER = "U.S. Census Bureau"

RETAIL = "Advance Monthly Sales for Retail and Food Services"
DURABLE = "Advance Report on Durable Goods--Manufacturers' Shipments, Inventories, and Orders"
M3 = "Full Report - Manufacturers' Shipments, Inventories and Orders"
MTIS = "Manufacturing and Trade: Inventories and Sales"
WHOLESALE = "Monthly Wholesale Trade: Sales and Inventories"
CONSTRUCTION = "Construction Spending (Construction Put in Place)"
NEW_SALES = "New Residential Sales"
VACANCIES = "Housing Vacancies and Homeownership"
CENSUS_RELEASES = (RETAIL, DURABLE, M3, MTIS, WHOLESALE, CONSTRUCTION, NEW_SALES, VACANCIES)

Cycle = Literal["leading", "coincident", "lagging"]
Dimension = Literal["growth", "housing", "inflation", "labour", "external", "sentiment"]

_SPENDING = "Spending moves with the cycle as it happens."
_ORDERS = "Orders for factory goods lead production and hiring."
_STOCKS = "Firms build and run down stocks after demand has already changed."
_BUILD = "Building put in place follows permits and moves with the cycle."
_HOUSING = "Housing demand reacts early to interest rates and incomes."


@dataclass(frozen=True)
class CensusSeries:
    id: str  # QuFin id: CENSUS_<dataset>_<data type>_<category>
    dataset: str
    data_type: str
    category: str
    seasonally_adjusted: bool
    frequency: Literal["Monthly", "Quarterly"]
    units: str
    release: str
    concept: str
    dimension: Dimension
    cycle: Cycle
    cycle_reason: str
    unit_kind: str
    currency: str | None
    change: Literal["pct", "diff"]


def _s(
    dataset: str,
    data_type: str,
    category: str,
    sa: bool,
    release: str,
    concept: str,
    dimension: Dimension,
    cycle: Cycle,
    reason: str,
    units: str = "Millions of Dollars",
    kind: str = "amount_currency",
    change: Literal["pct", "diff"] = "pct",
    frequency: Literal["Monthly", "Quarterly"] = "Monthly",
) -> CensusSeries:
    currency = "USD" if kind == "amount_currency" else None
    return CensusSeries(
        f"CENSUS_{dataset.upper()}_{data_type}_{category}",
        dataset,
        data_type,
        category,
        sa,
        frequency,
        units,
        release,
        concept,
        dimension,
        cycle,
        reason,
        kind,
        currency,
        change,
    )


# Value of Construction Put in Place: the API holds 2002 on, Census's own seasonally adjusted
# history workbooks hold 1993 on (equal to the API to the last digit over its 298 shared months,
# checked 19 Dec 2026): series id -> (file, column of the workbook).
CONSTRUCTION_FILES: dict[str, tuple[str, int]] = {
    "CENSUS_VIP_V_AXXXX": ("privsatime", 1),
    "CENSUS_VIP_P_AXXXX": ("pubsatime", 1),
    "CENSUS_VIP_T_A00XX": ("totsatime", 2),
    "CENSUS_VIP_T_ANRXX": ("totsatime", 3),
}

CENSUS_SERIES: tuple[CensusSeries, ...] = (
    _s(
        "marts",
        "SM",
        "44X72",
        True,
        RETAIL,
        "retail_food_services_sales",
        "growth",
        "coincident",
        _SPENDING,
    ),
    _s(
        "marts",
        "SM",
        "44Y72",
        True,
        RETAIL,
        "retail_sales_ex_autos",
        "growth",
        "coincident",
        _SPENDING,
    ),
    _s("marts", "SM", "441", True, RETAIL, "auto_dealer_sales", "growth", "coincident", _SPENDING),
    _s("advm3", "NO", "MDM", True, DURABLE, "durable_goods_orders", "growth", "leading", _ORDERS),
    _s(
        "advm3",
        "NO",
        "DXT",
        True,
        DURABLE,
        "durable_goods_orders_ex_transport",
        "growth",
        "leading",
        _ORDERS,
    ),
    _s("m3", "NO", "MTM", True, M3, "factory_orders", "growth", "leading", _ORDERS),
    _s("m3", "VS", "MTM", True, M3, "factory_shipments", "growth", "coincident", _SPENDING),
    _s("m3", "UO", "MTM", True, M3, "factory_unfilled_orders", "growth", "lagging", _STOCKS),
    _s("m3", "TI", "MTM", True, M3, "factory_inventories", "growth", "lagging", _STOCKS),
    _s("mtis", "SM", "TOTBUS", True, MTIS, "business_sales", "growth", "coincident", _SPENDING),
    _s("mwts", "SM", "42", True, WHOLESALE, "wholesale_sales", "growth", "coincident", _SPENDING),
    _s("mwts", "IM", "42", True, WHOLESALE, "wholesale_inventories", "growth", "lagging", _STOCKS),
    _s(
        "vip",
        "V",
        "AXXXX",
        True,
        CONSTRUCTION,
        "private_construction_spending",
        "growth",
        "lagging",
        _BUILD,
    ),
    _s(
        "vip",
        "P",
        "AXXXX",
        True,
        CONSTRUCTION,
        "public_construction_spending",
        "growth",
        "lagging",
        _BUILD,
    ),
    _s(
        "vip",
        "T",
        "A00XX",
        True,
        CONSTRUCTION,
        "residential_construction_spending",
        "housing",
        "leading",
        _HOUSING,
    ),
    _s(
        "vip",
        "T",
        "ANRXX",
        True,
        CONSTRUCTION,
        "nonresidential_construction_spending",
        "growth",
        "lagging",
        _BUILD,
    ),
    _s(
        "ressales",
        "MONSUP",
        "FORSALE",
        True,
        NEW_SALES,
        "new_home_months_supply",
        "housing",
        "leading",
        _HOUSING,
        "Months' Supply",
        "other",
        "diff",
    ),
    _s(
        "ressales",
        "MEDIAN",
        "SOLD",
        False,
        NEW_SALES,
        "new_home_median_price",
        "housing",
        "lagging",
        "Prices follow demand with a lag.",
        "Dollars",
    ),
    _s(
        "ressales",
        "TOTAL",
        "FORSALE",
        True,
        NEW_SALES,
        "new_homes_for_sale",
        "housing",
        "lagging",
        _STOCKS,
        "Thousands of Units",
        "count",
    ),
    _s(
        "hv",
        "RVR",
        "RATE",
        False,
        VACANCIES,
        "rental_vacancy_rate",
        "housing",
        "lagging",
        _HOUSING,
        "Percent",
        "rate_percent",
        "diff",
        "Quarterly",
    ),
    _s(
        "hv",
        "HVR",
        "RATE",
        False,
        VACANCIES,
        "homeowner_vacancy_rate",
        "housing",
        "lagging",
        _HOUSING,
        "Percent",
        "rate_percent",
        "diff",
        "Quarterly",
    ),
    _s(
        "hv",
        "HOR",
        "RATE",
        False,
        VACANCIES,
        "homeownership_rate",
        "housing",
        "lagging",
        _HOUSING,
        "Percent",
        "rate_percent",
        "diff",
        "Quarterly",
    ),
)
CENSUS_BY_ID = {s.id: s for s in CENSUS_SERIES}
