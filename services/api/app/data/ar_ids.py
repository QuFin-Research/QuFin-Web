"""Argentina's real GDP from its statistics office, INDEC (rule 38: the country's own source first).

Read 30 Dec 2026 from the government's open data service. The IMF's copy was compared over all 90
quarters: INDEC's figures are exactly four times it, because INDEC states quarters as a yearly
rate. INDEC published 2026 Q2 on 17 September 2026; the open data service follows, so a quarter is
dated the 28th of the sixth month after it begins, late (rule 9).
"""

from dataclasses import dataclass
from datetime import date

from app.data.banxico_ids import _later

AR_COUNTRY = "AR"
INDEC_PUBLISHER = "INDEC"


@dataclass(frozen=True)
class ArSeries:
    id: str
    code: str  # the series id in the time series service
    title: str
    units: str
    concept: str
    release_name: str


AR_SERIES: tuple[ArSeries, ...] = (
    ArSeries(
        "INDEC_REAL_GDP",
        "3.2_OGP_D_2004_T_17",
        "Real GDP of Argentina, seasonally adjusted, yearly rate",
        "Millions of national currency, constant 2004 prices",
        "real_gdp",
        "INDEC quarterly national accounts",
    ),
)
AR_BY_ID = {s.id: s for s in AR_SERIES}


def indec_release(period: date) -> date:
    return _later(period, 5, 28)
