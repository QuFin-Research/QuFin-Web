"""ECB series about one country outside the euro area (read 29 Dec 2026).

The bank loans are the ECB's copies of the national central bank's figures, in euro; Denmark's
krone is pegged to the euro, so the rate hardly moves them. The stress indices are the ECB's own.
"""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class EcbCountrySeries:
    id: str  # dataflow + "." + series key
    country: str
    concept: str
    dimension: Literal["policy", "sentiment"]
    cycle: Literal["leading", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]
    unit_kind: Literal["amount_currency", "index"]
    currency: str | None
    release_name: str
    frequency: Literal["Daily", "Monthly"] = "Monthly"


_LOANS = "Lending follows output and confirms the cycle after it has turned."
_STRESS = "Stress in markets comes before weaker spending."
_CLIFS = "ECB Country-Level Index of Financial Stress"

ECB_COUNTRY_SERIES: tuple[EcbCountrySeries, ...] = (
    *(
        EcbCountrySeries(
            f"BSI.M.DK.N.A.{item}.A.1.U6.{sector}.Z01.E", "DK", concept, "policy", "lagging",
            _LOANS, "pct", "amount_currency", "EUR", "ECB balance sheet statistics of banks",
        )
        for item, sector, concept in (
            ("A20", "2240", "business_loans"),
            ("A21", "2250", "consumer_credit"),
        )
    ),
    EcbCountrySeries(
        "CISS.D.GB.Z0Z.4F.EC.SS_CIN.IDX", "GB", "financial_stress", "sentiment", "leading",
        _STRESS, "diff", "index", None, "ECB CISS", "Daily",
    ),
    *(
        EcbCountrySeries(
            f"CLIFS.M.{area}._Z.4F.EC.CLIFS_CI.IDX", area, f"{area.lower()}_financial_stress",
            "sentiment", "leading", _STRESS, "diff", "index", None, _CLIFS,
        )
        for area in ("SE", "DK")
    ),
)  # fmt: skip
