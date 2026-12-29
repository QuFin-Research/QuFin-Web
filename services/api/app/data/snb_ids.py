"""Switzerland series from the Swiss National Bank (SNB) data portal.

The SNB compiles the balance of payments and the monetary aggregates and publishes the
Confederation money-market rate, so it is the original producer of these (rule 38). Terms: non-
commercial use only (snb.ch copyright page, read 22 Dec 2026); QuFin is declared non-commercial
(docs/licence-register.md) and the series carry the "License" tag (`app/data/licences.py`).
Each series is one row set of a cube, picked by dimension codes verified against the cube's
`/dimensions/en` on 23 Dec 2026. `release` is (months after the period's first month, day), dated
late (rule 9): the quarterly balance of payments for Q3 appeared on 22 Dec, monetary aggregates
for November on 21 Dec, the monthly money-market rate on the 1st of the next month.
"""

from dataclasses import dataclass
from typing import Literal

SNB_COUNTRY = "CH"
SNB_PUBLISHER = "Swiss National Bank"


@dataclass(frozen=True)
class SnbSeries:
    id: str
    cube: str
    codes: tuple[str, ...]  # dimension codes after the date, in the cube's order
    title: str
    units: str
    concept: str
    dimension: Literal["growth", "inflation", "labour", "policy", "external", "fiscal", "markets"]
    unit_kind: str
    currency: str | None
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]
    release_name: str
    release: tuple[int, int]
    frequency: Literal["Monthly", "Quarterly"]
    adjustment: str = "Not Seasonally Adjusted"


_BOP = "SNB balance of payments"
_MON = "SNB monetary aggregates"
SNB_SERIES: tuple[SnbSeries, ...] = (
    SnbSeries(
        "SNB_CURRENT_ACCOUNT",
        "bopcurrq",
        ("L0", "S"),
        "Current account balance, quarterly",
        "Millions of Swiss francs",
        "current_account",
        "external",
        "amount_currency",
        "CHF",
        "lagging",
        "Trade and income flows follow output and exchange rates with a lag.",
        "diff",
        _BOP,
        (5, 25),
        "Quarterly",
    ),
    SnbSeries(
        "SNB_GOODS_BALANCE",
        "bopcurrq",
        ("T0", "S"),
        "Goods balance of payments, total, quarterly",
        "Millions of Swiss francs",
        "merchandise_trade_balance",
        "external",
        "amount_currency",
        "CHF",
        "coincident",
        "Exports and imports of goods move with demand as the cycle runs.",
        "diff",
        _BOP,
        (5, 25),
        "Quarterly",
    ),
    SnbSeries(
        "SNB_M3",
        "snbmonagg",
        ("B", "GM3"),
        "Monetary aggregate M3, level, month average",
        "Millions of Swiss francs",
        "money_supply",
        "policy",
        "amount_currency",
        "CHF",
        "leading",
        "Money growth feeds spending and prices with a lag.",
        "pct",
        _MON,
        (1, 23),
        "Monthly",
    ),
    SnbSeries(
        "SNB_BILL_3M",
        "zimoma",
        ("EG3M",),
        "Swiss Confederation 3-month money market debt register claims, monthly average",
        "Percent",
        "yield_3m",
        "markets",
        "rate_percent",
        None,
        "leading",
        "Short rates follow the policy rate closely, which leads the cycle.",
        "diff",
        "SNB money market rates",
        (1, 2),
        "Monthly",
    ),
    # Month-end spot rates. The cube starts in January 1988, equals the closed cube `rendoblim` (the
    # 2002 method) in all 451 shared months, and uses a new method from August 2025 (26 Dec 2026).
    *(
        SnbSeries(
            f"SNB_YIELD_{years}Y",
            "rendeiduebm",
            ("CHF", f"{years}J"),
            f"Spot interest rate on Swiss Confederation bonds, {years} years, month-end",
            "Percent",
            f"yield_{years}y",
            "policy",
            "rate_percent",
            None,
            "leading",
            reason,
            "diff",
            "SNB bond yields",
            (1, 2),
            "Monthly",
        )
        for years, reason in (
            (2, "The 2-year yield prices the expected policy path ahead of the data."),
            (10, "Bond yields price expected growth and policy before they show in the data."),
        )
    ),
    SnbSeries(
        "SNB_MACHINERY_ORDERS",
        "indumem",
        ("T0",),
        "New orders in the machinery, electrical and metal industries",
        "Index",
        "ch_machinery_orders",
        "growth",
        "index",
        None,
        "leading",
        "Orders arrive before factories produce.",
        "pct",
        "SNB: Swissmem survey of the machinery industry",
        (5, 28),
        "Quarterly",
    ),
    SnbSeries(
        "SNB_UNSECURED_LOANS",
        "bakredsekbm",
        ("AV1", "UN", "F", "AA"),
        "Unsecured bank loans to households, amount drawn",
        "Millions of Swiss francs",
        "ch_unsecured_household_loans",
        "policy",
        "amount_currency",
        "CHF",
        "lagging",
        "Lending follows output and confirms the cycle after it has turned.",
        "pct",
        "SNB monthly bank statistics",
        (2, 28),
        "Monthly",
    ),
)
SNB_BY_ID = {s.id: s for s in SNB_SERIES}
