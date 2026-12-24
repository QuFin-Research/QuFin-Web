"""India's international investment position from the IMF (IIP dataset, BPM6, US dollars).

India's own sites did not answer from this machine on 24 Dec 2026 (the Ministry of Statistics and
the Reserve Bank's database time out, the Reserve Bank's site returns 403, data.gov.in's robots.txt
forbids automated access), so India is read from the aggregators of rule 37. The other India
series are in `gap_ids.py` (OECD_*_IND) and FRED (XTNTVA01INM667S). Replace each with the original
producer when it can be read (rule 16, *Replacing a series*).
"""

from dataclasses import dataclass
from typing import Literal

IN_COUNTRY = "IN"
IMF_IIP_FLOW = "IMF.STA,IIP"
IMF_IIP_RELEASE = "International Investment Position (IMF)"


@dataclass(frozen=True)
class ImfIipSeries:
    id: str
    key: str
    title: str
    concept: str
    change: Literal["pct", "diff"]


IMF_IIP_SERIES: tuple[ImfIipSeries, ...] = (
    ImfIipSeries(
        "IMF_IIP_NET_IND",
        "IND.NETAL_P.NIIP.USD.Q",
        "Net international investment position, IND",
        "net_international_investment_position",
        "diff",
    ),
    ImfIipSeries(
        "IMF_IIP_ASSETS_IND",
        "IND.A_P.IIP.USD.Q",
        "International investment position, total assets, IND",
        "external_assets",
        "pct",
    ),
    ImfIipSeries(
        "IMF_IIP_LIABILITIES_IND",
        "IND.L_P.IIP.USD.Q",
        "International investment position, total liabilities, IND",
        "external_liabilities",
        "pct",
    ),
)
IMF_IIP_BY_ID = {s.id: s for s in IMF_IIP_SERIES}
IIP_REASON = "Positions build up from past flows and prices."
