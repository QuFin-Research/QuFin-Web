"""Euro area balance of payments and international investment position from the ECB (BPS).

The ECB compiles the euro-area account (original producer, rule 38). Keys read on 16 Dec 2026
from the ECB Data API; BP6, BOP and ESB are discontinued. The aggregate is the 21-member euro
area ("I10", fixed composition with Bulgaria, ending at the latest month 2026-09); the previous
"I9" (20 members) stops at 2025-12. Monthly seasonally adjusted series start in 2013 (the ECB's
monthly adjusted history), the capital account in 1999. Amounts are millions of euro.

Key: FREQ.ADJUSTMENT.REF_AREA.COUNTERPART_AREA.REF_SECTOR.COUNTERPART_SECTOR.FLOW_STOCK_ENTRY.
ACCOUNTING_ENTRY.INT_ACC_ITEM.FUNCTIONAL_CAT.INSTR_ASSET.MATURITY.UNIT_MEASURE.CURRENCY_DENOM.
VALUATION.COMPILATION_METHOD.DATA_COMPILATION ("ALL" = all data).
"""

from dataclasses import dataclass
from typing import Literal

FLOW = "BPS"
_AREA = "W1.S1.S1"  # the world, total economy on both sides
_TAIL = "_Z._Z._Z.EUR._T._X.N.ALL"
_STOCK_TAIL = "FA._T.F._Z.EUR._T._X.N.ALL"

_BALANCE = "A balance: it crosses zero, so its change is in points of its own unit."
_FLOW = "Receipts and payments follow demand at home and abroad."
_POSITION = "What a region owes abroad builds up slowly and follows the cycle."


@dataclass(frozen=True)
class EcbBop:
    id: str  # BPS.<key>
    concept: str
    frequency: Literal["Monthly", "Quarterly"]
    adjustment: str
    title: str
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]


def _monthly(
    adj: str, entry: str, item: str, concept: str, title: str, cycle: str, reason: str, change: str
) -> EcbBop:
    name = "Seasonally Adjusted" if adj == "Y" else "Not Seasonally Adjusted"
    key = f"{FLOW}.M.{adj}.I10.{_AREA}.T.{entry}.{item}.{_TAIL}"
    return EcbBop(key, concept, "Monthly", name, title, cycle, reason, change)  # type: ignore[arg-type]


def _stock(entry: str, concept: str, title: str) -> EcbBop:
    key = f"{FLOW}.Q.N.I10.{_AREA}.LE.{entry}.{_STOCK_TAIL}"
    change: Literal["pct", "diff"] = "diff" if entry == "N" else "pct"
    return EcbBop(
        key, concept, "Quarterly", "Not Seasonally Adjusted", title, "lagging", _POSITION, change
    )


ECB_BOP: tuple[EcbBop, ...] = (
    _monthly(
        "Y", "B", "G", "merchandise_trade_balance", "Balance of goods", "lagging", _BALANCE, "diff"
    ),
    _monthly("Y", "C", "G", "goods_exports", "Exports of goods", "coincident", _FLOW, "pct"),
    _monthly("Y", "D", "G", "goods_imports", "Imports of goods", "coincident", _FLOW, "pct"),
    _monthly("Y", "B", "S", "services_balance", "Balance of services", "lagging", _BALANCE, "diff"),
    _monthly("Y", "C", "S", "services_exports", "Exports of services", "coincident", _FLOW, "pct"),
    _monthly("Y", "D", "S", "services_imports", "Imports of services", "coincident", _FLOW, "pct"),
    _monthly(
        "N",
        "B",
        "GS",
        "trade_balance",
        "Balance of goods and services",
        "lagging",
        _BALANCE,
        "diff",
    ),
    _monthly(
        "Y",
        "B",
        "IN1",
        "primary_income_balance",
        "Primary income balance",
        "lagging",
        _BALANCE,
        "diff",
    ),
    _monthly(
        "Y",
        "B",
        "IN2",
        "secondary_income_balance",
        "Secondary income balance",
        "lagging",
        _BALANCE,
        "diff",
    ),
    _monthly(
        "N",
        "B",
        "KA",
        "capital_account_balance",
        "Capital account balance",
        "lagging",
        _BALANCE,
        "diff",
    ),
    _stock("N", "net_international_investment_position", "International investment position, net"),
    _stock("A", "external_assets", "International investment position, total assets"),
    _stock("L", "external_liabilities", "International investment position, total liabilities"),
)
ECB_BOP_BY_ID = {s.id: s for s in ECB_BOP}
