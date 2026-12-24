"""Series read from the IMF where no national source can be: India and New Zealand.

India's own sites did not answer from this machine on 24 Dec 2026 (the Ministry of Statistics and
the Reserve Bank's database time out, the Reserve Bank's site returns 403, data.gov.in's robots.txt
forbids automated access). The Reserve Bank of New Zealand's robots.txt bars AI agents by name, and
Stats NZ's file holds no investment position levels. Replace each with the original producer when
it can be read (rule 16, *Replacing a series*). The IMF's values are in single units of currency.
"""

from dataclasses import dataclass
from typing import Literal

_STOCK = "Positions build up from past flows and prices."


@dataclass(frozen=True)
class ImfFlowSeries:
    id: str
    country: str  # ISO2
    flow: str
    key: str
    title: str
    units: str
    concept: str
    dimension: Literal["external", "policy"]
    currency: str
    cycle: Literal["leading", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]
    release: str
    frequency: Literal["Monthly", "Quarterly"]


def _iip(area: str, iso2: str, part: str, code: str, what: str, concept: str) -> ImfFlowSeries:
    return ImfFlowSeries(
        f"IMF_IIP_{part}_{area}",
        iso2,
        "IMF.STA,IIP",
        f"{area}.{code}.USD.Q",
        f"{what}, {area}",
        "U.S. Dollars",
        concept,
        "external",
        "USD",
        "lagging",
        _STOCK,
        "diff" if part == "NET" else "pct",
        "International Investment Position (IMF)",
        "Quarterly",
    )


IMF_FLOW_SERIES: tuple[ImfFlowSeries, ...] = (
    *(
        _iip(area, iso2, part, code, what, concept)
        for area, iso2 in (("IND", "IN"), ("NZL", "NZ"))
        for part, code, what, concept in (
            (
                "NET",
                "NETAL_P.NIIP",
                "Net international investment position",
                "net_international_investment_position",
            ),
            (
                "ASSETS",
                "A_P.IIP",
                "International investment position, total assets",
                "external_assets",
            ),
            (
                "LIABILITIES",
                "L_P.IIP",
                "International investment position, total liabilities",
                "external_liabilities",
            ),
        )
    ),
    ImfFlowSeries(
        "IMF_BROAD_MONEY_NZL",
        "NZ",
        "IMF.STA,MFS_MA",
        "NZL.BM_MAI.XDC.M",
        "Broad money, end of period, NZL",
        "New Zealand Dollars",
        "money_supply",
        "policy",
        "NZD",
        "leading",
        "Money growth feeds spending and prices with a lag.",
        "pct",
        "Monetary and Financial Statistics (IMF)",
        "Monthly",
    ),
)
IMF_FLOW_BY_ID = {s.id: s for s in IMF_FLOW_SERIES}
