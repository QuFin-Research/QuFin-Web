"""China's factory output and retail sales, read from the statistics office's monthly releases.

The National Bureau of Statistics (NBS) publishes both each month at 10:00 Beijing time, in English,
at https://www.stats.gov.cn/english/PressRelease/. Its database refuses automated requests, so the
release pages are read instead. The list there holds the latest 500 releases of every kind (back to
the middle of 2024 on 26 Dec 2026); the pages before it stay online, so every address is kept here.
Older months come from the OECD's copy of the same NBS figures (`app/jobs/older_history.py`).

January and February are published together because the Spring Festival moves between them. Output
growth for the two months is stored in February and January is left empty. Retail sales are split
into two equal halves, as the OECD's copy does for 2012 to 2023.
"""

from dataclasses import dataclass
from typing import Literal

NBS_PUBLISHER = "National Bureau of Statistics of China"
NBS_COUNTRY = "CN"


@dataclass(frozen=True)
class NbsSeries:
    id: str
    kind: Literal["industry", "retail"]
    title: str
    units: str
    concept: str
    unit_kind: str
    currency: str | None
    change: Literal["pct", "diff"]
    published_as_change: bool
    cycle_reason: str
    release_name: str
    dimension: Literal["growth"] = "growth"
    cycle: Literal["coincident"] = "coincident"
    frequency: Literal["Monthly"] = "Monthly"
    adjustment: str = "Not Seasonally Adjusted"


NBS_SERIES: tuple[NbsSeries, ...] = (
    NbsSeries(
        "NBS_INDUSTRIAL_OUTPUT_YOY",
        "industry",
        "Value added of industrial enterprises above the designated size, real growth on the same "
        "month of the previous year",
        "Percentage change",
        "industrial_production",
        "rate_percent",
        None,
        "diff",
        True,
        "Output is the cycle itself: production moves with it.",
        "NBS industrial production",
    ),
    NbsSeries(
        "NBS_RETAIL_SALES",
        "retail",
        "Total retail sales of consumer goods, including catering, current prices",
        "Millions of Chinese yuan",
        "retail_food_services_sales",
        "amount_currency",
        "CNY",
        "pct",
        False,
        "Households spend as the cycle runs.",
        "NBS retail sales",
    ),
)
NBS_BY_ID = {s.id: s for s in NBS_SERIES}

# Reference month (the last one a release covers) and its page under /english/PressRelease/.
NBS_RELEASES: dict[str, dict[str, str]] = {
    "industry": {
        "2021-02": "202103/t20210316_1814916",
        "2022-02": "202203/t20220317_1828814",
        "2023-02": "202303/t20230317_1937565",
        "2023-12": "202401/t20240125_1946873",
        "2024-02": "202403/t20240325_1948159",
        "2024-03": "202404/t20240424_1948689",
        "2024-04": "202406/t20240603_1954231",
        "2024-05": "202406/t20240625_1955166",
        "2024-06": "202408/t20240819_1956020",
        "2024-07": "202408/t20240822_1956037",
        "2024-08": "202409/t20240924_1956647",
        "2024-09": "202410/t20241025_1957152",
        "2024-10": "202411/t20241127_1957585",
        "2024-11": "202412/t20241223_1957828",
        "2024-12": "202501/t20250124_1958448",
        "2025-02": "202503/t20250324_1959133",
        "2025-03": "202504/t20250425_1959455",
        "2025-04": "202505/t20250526_1959952",
        "2025-05": "202506/t20250620_1960222",
        "2025-06": "202507/t20250728_1960508",
        "2025-07": "202508/t20250821_1960853",
        "2025-08": "202509/t20250916_1961290",
        "2025-09": "202510/t20251022_1961661",
        "2025-10": "202511/t20251117_1961875",
        "2025-11": "202512/t20251218_1962111",
        "2025-12": "202601/t20260120_1962350",
        "2026-02": "202603/t20260317_1962800",
        "2026-03": "202604/t20260417_1963356",
        "2026-04": "202605/t20260519_1963760",
        "2026-05": "202606/t20260617_1963964",
        "2026-06": "202607/t20260717_1964159",
        "2026-07": "202608/t20260818_1965071",
        "2026-08": "202609/t20260917_1965348",
        "2026-09": "202610/t20261020_1965665",
        "2026-10": "202611/t20261117_1965883",
        "2026-11": "202612/t20261217_1966113",
    },
    "retail": {
        "2023-11": "202312/t20231221_1945707",
        "2023-12": "202402/t20240201_1947119",
        "2024-02": "202403/t20240328_1948184",
        "2024-03": "202404/t20240424_1948700",
        "2024-04": "202406/t20240603_1954214",
        "2024-05": "202406/t20240625_1955167",
        "2024-06": "202408/t20240819_1956017",
        "2024-07": "202408/t20240822_1956034",
        "2024-08": "202409/t20240924_1956654",
        "2024-09": "202410/t20241025_1957147",
        "2024-10": "202411/t20241128_1957594",
        "2024-11": "202412/t20241223_1957835",
        "2024-12": "202501/t20250124_1958445",
        "2025-02": "202503/t20250324_1959130",
        "2025-03": "202504/t20250425_1959459",
        "2025-04": "202505/t20250526_1959954",
        "2025-05": "202506/t20250620_1960221",
        "2025-06": "202508/t20250805_1960595",
        "2025-07": "202508/t20250821_1960854",
        "2025-08": "202509/t20250916_1961288",
        "2025-09": "202510/t20251022_1961656",
        "2025-10": "202511/t20251117_1961879",
        "2025-11": "202512/t20251218_1962115",
        "2025-12": "202601/t20260120_1962354",
        "2026-02": "202603/t20260317_1962805",
        "2026-03": "202604/t20260417_1963351",
        "2026-04": "202605/t20260519_1963757",
        "2026-05": "202606/t20260617_1963969",
        "2026-06": "202607/t20260717_1964156",
        "2026-07": "202608/t20260819_1965078",
        "2026-08": "202609/t20260916_1965341",
        "2026-09": "202610/t20261020_1965662",
        "2026-10": "202611/t20261117_1965878",
        "2026-11": "202612/t20261217_1966110",
    },
}
