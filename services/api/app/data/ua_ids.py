"""Ukraine's business outlook index, from the National Bank of Ukraine (rule 38).

The index is 100 plus the average of five balances of opinion for the next 12 months: finances,
sales, construction spending, machinery spending and staff. Recomputed from the Bank's own rows on
26 Dec 2026, it is equal in all 74 quarters. The Bank publishes about 16 days after the quarter
(18 Jan 2027 for 2026 Q4), so the release is dated the 20th, late (rule 9). Terms: name the source
(https://bank.gov.ua/en/useterms, read 26 Dec 2026).
"""

from dataclasses import dataclass

UA_COUNTRY = "UA"
NBU_PUBLISHER = "National Bank of Ukraine"


@dataclass(frozen=True)
class UaSeries:
    id: str
    row: str  # the row's name in the workbook
    title: str
    units: str
    concept: str
    release_name: str
    release: tuple[int, int]  # (months after the quarter's first month, day)


UA_SERIES: tuple[UaSeries, ...] = (
    UaSeries(
        "NBU_BUSINESS_OUTLOOK",
        "Business outlook index for next 12 months, %",
        "Business outlook index, next 12 months, all surveyed companies",
        "Index, 100 = as many positive as negative answers",
        "business_confidence",
        "NBU Business Outlook Survey",
        (3, 20),
    ),
)
UA_BY_ID = {s.id: s for s in UA_SERIES}
