"""US international transactions and investment position from the BEA Data API (rule 38: the
publisher itself, for what FRED does not carry as separate series).

FRED carries the monthly trade balance (`BOPGSTB`). The current account keeps its FRED id
`IEABC` but is read here since 25 Dec 2026: FRED's copy starts in 1999, BEA's own in 1960 (rule
40). The others are the components BEA's international accounts page lists: the goods, services,
primary-income, secondary-income and capital-account balances, exports and imports of goods and
of services (quarterly, seasonally adjusted, millions of dollars, not annualised), and the
international investment position at the end of each quarter (net, assets and liabilities). Left
for later: the annual tables (direct investment by country and industry, multinational
enterprises, services by type and country).
"""

from dataclasses import dataclass
from datetime import date
from typing import Literal

BEA_COUNTRY = "US"
BEA_HISTORY_START = date(1990, 1, 1)  # rule 33
BEA_RELEASE = "U.S. International Transactions and Investment Position"
BEA_PUBLISHER = "Bureau of Economic Analysis (US)"

_BALANCE = "Trade and income balances adjust after the cycle has turned."
_FLOW = "Exports and imports move with demand at home and abroad as the cycle does."
_POSITION = "What a country owes abroad builds up slowly and follows the cycle."

Cycle = Literal["leading", "coincident", "lagging"]
Change = Literal["pct", "diff"]


@dataclass(frozen=True)
class BeaSeries:
    id: str  # QuFin id: BEA_<dataset>_<code>, or the id the series was first held under
    dataset: Literal["ITA", "IIP"]
    code: str  # the indicator (ITA) or type of investment (IIP)
    concept: str
    cycle: Cycle
    cycle_reason: str
    change: Change


def _ita(code: str, concept: str, cycle: Cycle, reason: str, change: Change) -> BeaSeries:
    return BeaSeries(f"BEA_ITA_{code.upper()}", "ITA", code, concept, cycle, reason, change)


def _iip(code: str, concept: str) -> BeaSeries:
    return BeaSeries(f"BEA_IIP_{code.upper()}", "IIP", code, concept, "lagging", _POSITION, "diff")


BEA_SERIES: tuple[BeaSeries, ...] = (
    BeaSeries("IEABC", "ITA", "BalCurrAcct", "current_account", "lagging", _BALANCE, "diff"),
    _ita("BalGds", "merchandise_trade_balance", "lagging", _BALANCE, "diff"),
    _ita("BalServ", "services_balance", "lagging", _BALANCE, "diff"),
    _ita("BalPrimInc", "primary_income_balance", "lagging", _BALANCE, "diff"),
    _ita("BalSecInc", "secondary_income_balance", "lagging", _BALANCE, "diff"),
    _ita("BalCapAcct", "capital_account_balance", "lagging", _BALANCE, "diff"),
    _ita("ExpGds", "goods_exports", "coincident", _FLOW, "pct"),
    _ita("ImpGds", "goods_imports", "coincident", _FLOW, "pct"),
    _ita("ExpServ", "services_exports", "coincident", _FLOW, "pct"),
    _ita("ImpServ", "services_imports", "coincident", _FLOW, "pct"),
    _iip("Net", "net_international_investment_position"),
    _iip("FinAssets", "external_assets"),
    _iip("FinLiabs", "external_liabilities"),
)
BEA_BY_ID = {s.id: s for s in BEA_SERIES}
