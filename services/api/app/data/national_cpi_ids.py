"""Consumer prices, 12-month rate, from national publishers that replace the IMF's copy (rule 38).

Read on 1 Jan 2027:
- Moldova: the National Bureau of Statistics' PxWeb service. Table PRE012600 holds the published
  rate ("corresponding month of the previous year = 100") from January 2000; table PRE012300 holds
  the index (December 1993 = 100) from January 1994. Terms: CC BY 4.0.
- Nigeria: the Central Bank of Nigeria's table of the National Bureau of Statistics' headline rate,
  from January 2003. Terms: copying allowed with the Bank named and the contents unaltered.
"""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class NationalCpi:
    id: str
    source: Literal["statmd", "cbn"]
    country: str
    publisher: str
    title: str
    release_name: str
    release: tuple[int, int]  # (months after the month's first day, day): late is safe (rule 9)
    predecessor: str


NATIONAL_CPI: tuple[NationalCpi, ...] = (
    NationalCpi(
        "STATMD_CPI",
        "statmd",
        "MD",
        "National Bureau of Statistics of the Republic of Moldova",
        "Consumer price index, all items, annual rate of change",
        "Moldova consumer price index",
        (1, 12),
        "IMF_CPI_MDA",
    ),
    NationalCpi(
        "CBN_CPI",
        "cbn",
        "NG",
        "Central Bank of Nigeria",
        "Headline inflation, all items, annual rate of change",
        "Nigeria consumer price index",
        (1, 18),
        "IMF_CPI_NGA",
    ),
)
NATIONAL_CPI_BY_ID = {s.id: s for s in NATIONAL_CPI}
