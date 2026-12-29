"""Switzerland series from the Federal Statistical Office (FSO), the original producer.

Terms read 22 Dec 2026 (opendata.swiss, "terms_by"): open use, source named. Each series is one
key of an SDMX cube (`flow`, `key`). `release` is (months after the period's first month, day of
that month), dated late (rule 9): retail turnover reached the service by the first week of the
second month after the period, wholesale a month later, the quarterly cubes by mid-December
for the third quarter.
Verified at the publisher on 22 Dec 2026 against the cube's code lists.
"""

from dataclasses import dataclass
from typing import Literal

FSO_COUNTRY = "CH"
FSO_PUBLISHER = "Federal Statistical Office (FSO)"
_KEU = "CH1.KEU,DF_KEU_M1"
_TURNOVER = "Economic survey on turnover for the secondary and tertiary sectors"


@dataclass(frozen=True)
class FsoSeries:
    id: str
    flow: str  # "CH1.KEU,DF_KEU_M1"
    key: str  # one code per dimension, dot separated
    title: str
    units: str
    concept: str
    dimension: Literal["growth", "inflation", "labour", "policy", "external", "fiscal", "housing"]
    unit_kind: str
    currency: str | None
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]
    release_name: str
    release: tuple[int, int]
    adjustment: str
    frequency: Literal["Monthly", "Quarterly"] = "Monthly"


FSO_SERIES: tuple[FsoSeries, ...] = (
    FsoSeries(
        "FSO_RETAIL_SALES",
        _KEU,
        "47.Y.UTOT.IX.M",
        "Retail trade, nominal turnover index, calendar and seasonally adjusted",
        "Index (FSO base)",
        "retail_food_services_sales",
        "growth",
        "index",
        None,
        "coincident",
        "Households spend as the cycle runs.",
        "pct",
        "FSO turnover statistics",
        (2, 5),
        "Seasonally Adjusted",
    ),
    FsoSeries(
        "FSO_WHOLESALE_SALES",
        _KEU,
        "46.Y.UTOT.IX.M",
        "Wholesale trade, nominal turnover index, calendar and seasonally adjusted",
        "Index (FSO base)",
        "wholesale_sales",
        "growth",
        "index",
        None,
        "coincident",
        "Wholesalers sell what retailers and factories order as the cycle runs.",
        "pct",
        "FSO turnover statistics",
        (3, 5),
        "Seasonally Adjusted",
    ),
    FsoSeries(
        "FSO_JOB_VACANCIES",
        "CH1.BESTA,DF_BESTA_VAC1",
        "B-S.VAC_NBR_SEASADJ.Q",
        "Job vacancies, industry, construction and services, seasonally adjusted",
        "Number",
        "job_openings",
        "labour",
        "count",
        None,
        "leading",
        "Firms post vacancies before they hire.",
        "pct",
        "FSO job vacancy statistics",
        (5, 15),
        "Seasonally Adjusted",
        "Quarterly",
    ),
    FsoSeries(
        "FSO_EMPLOYMENT",
        "CH1.BESTA,DF_BESTA_EMPL1",
        "B-S.7._T.Q",
        "Jobs, industry, construction and services, total, seasonally adjusted",
        "Number",
        "employment",
        "labour",
        "count",
        None,
        "coincident",
        "Jobs rise and fall with output.",
        "pct",
        "FSO employment statistics",
        (5, 15),
        "Seasonally Adjusted",
        "Quarterly",
    ),
    FsoSeries(
        "FSO_CAR_REGISTRATIONS",
        "CH1.MFZ_IVS,DF_IVS_0_GENERAL_M",
        "_T._T.N.100._T.M",
        "New passenger cars registered",
        "Number",
        "auto_dealer_sales",
        "growth",
        "count",
        None,
        "leading",
        "Cars are the first big purchase households put off.",
        "pct",
        "FSO new registrations of road vehicles",
        (1, 28),
        "Not Seasonally Adjusted",
    ),
)
# Not loaded: the real retail turnover index (FSO `47.Y.PTOT.IX.M`, from 2000) duplicates the
# Eurostat series ESTAT_RETAIL_CH, which republishes it (rule 16). Rule 38 (original producer
# first) makes the FSO the better source; the change goes through the source decision and its
# measured release cycle, not through a second series (docs/assumptions-register.md).
FSO_BY_ID = {s.id: s for s in FSO_SERIES}
