"""Two-year government bond yields read from the central bank that publishes them.

Sweden: Sveriges Riksbank, daily from 1987, "Swedish Government Bond, maturity 2 years". The
Riksbank names Refinitiv as the source of the series, so it carries the "License" tag.
Germany: Deutsche Bundesbank, daily from 7 Aug 1997, the 2-year point of the term structure of
listed Federal securities (Svensson method). Both read at the source on 26 Dec 2026; the 10-year
yields of both countries are served monthly from Eurostat. `docs/licence-register.md` has the terms.
"""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class CentralBankYield:
    id: str
    source: Literal["riksbank", "bundesbank"]
    code: str  # the bank's own series key
    country: str
    title: str
    publisher: str
    release_name: str
    concept: str = "yield_2y"
    dimension: Literal["policy"] = "policy"
    units: str = "Percent per annum"
    frequency: Literal["Daily"] = "Daily"
    adjustment: str = "Not Seasonally Adjusted"
    cycle: Literal["leading"] = "leading"
    cycle_reason: str = "The 2-year yield prices the expected policy path ahead of the data."


CB_YIELDS: tuple[CentralBankYield, ...] = (
    CentralBankYield(
        "RIKSBANK_GVB_2Y",
        "riksbank",
        "SEGVB2YC",
        "SE",
        "Swedish government bond yield, 2-year maturity",
        "Sveriges Riksbank",
        "Riksbank market rates",
    ),
    CentralBankYield(
        "RIKSBANK_TB_3M",
        "riksbank",
        "SETB3MBENCH",
        "SE",
        "Swedish treasury bill yield, 3-month maturity",
        "Sveriges Riksbank",
        "Riksbank market rates",
        concept="yield_3m",
        cycle_reason="Short rates follow policy, which moves ahead of growth.",
    ),
    CentralBankYield(
        "BBK_YIELD_2Y",
        "bundesbank",
        "BBSIS/D.I.ZST.ZI.EUR.S1311.B.A604.R02XX.R.A.A._Z._Z.A",
        "DE",
        "Term structure of interest rates on listed Federal securities (Svensson method), "
        "residual maturity of 2 years",
        "Deutsche Bundesbank",
        "Bundesbank yields on Federal securities",
    ),
)
CB_YIELD_BY_ID = {s.id: s for s in CB_YIELDS}
