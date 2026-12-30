"""Goods trade volumes, and two more Norwegian series, from producers only this job reads (rule 38).

Read on 29 Dec 2026. The WTO publishes the same pairs; each producer here is monthly, or stands
behind the WTO's figure (findings: docs/assumptions-register.md). The United Kingdom, Hong Kong
and New Zealand are in the lists of their own offices (`gap_ids.py`, `hk_ids.py`, `nz_ids.py`).

None of these files gives a release date, so `release` is (months after the period's first month,
day), set after the usual day: late, never early (rule 9).
"""

from dataclasses import dataclass
from typing import Literal

_SA = "Seasonally Adjusted"
EXPORT_REASON = "Goods shipped abroad move with foreign demand in the same period."
IMPORT_REASON = "Goods bought from abroad move with domestic demand in the same period."
MONEY_REASON = "Money growth feeds spending and prices with a lag."
BALANCE_REASON = "Exports and imports of goods move with demand as the cycle runs."


@dataclass(frozen=True)
class TradeVolume:
    id: str
    source: Literal["boj_trade", "census_trade", "dosm", "ssb"]
    country: str  # ISO2
    key: str  # the column, file or flow code at the producer
    concept: Literal[
        "goods_export_volume", "goods_import_volume", "merchandise_trade_balance", "money_supply"
    ]
    title: str
    units: str
    adjustment: str
    unit_kind: Literal["index", "amount_currency"]
    currency: str | None
    publisher: str
    release_name: str
    release: tuple[int, int]
    frequency: Literal["Monthly", "Quarterly"]

    @property
    def dimension(self) -> Literal["external", "policy"]:
        return "policy" if self.concept == "money_supply" else "external"

    @property
    def cycle(self) -> Literal["leading", "coincident"]:
        return "leading" if self.concept == "money_supply" else "coincident"

    @property
    def change(self) -> Literal["pct", "diff"]:
        return "diff" if self.concept == "merchandise_trade_balance" else "pct"

    @property
    def cycle_reason(self) -> str:
        if self.concept == "merchandise_trade_balance":
            return BALANCE_REASON
        if self.concept == "money_supply":
            return MONEY_REASON
        return EXPORT_REASON if self.concept == "goods_export_volume" else IMPORT_REASON


def _pair(
    ids: tuple[str, str],
    source: Literal["boj_trade", "census_trade", "dosm", "ssb"],
    country: str,
    keys: tuple[str, str],
    titles: tuple[str, str],
    units: str,
    publisher: str,
    release_name: str,
    release: tuple[int, int],
    adjustment: str = _SA,
    currency: str | None = None,
    frequency: Literal["Monthly", "Quarterly"] = "Monthly",
) -> tuple[TradeVolume, TradeVolume]:
    def one(n: int, concept: Literal["goods_export_volume", "goods_import_volume"]) -> TradeVolume:
        return TradeVolume(
            ids[n], source, country, keys[n], concept, titles[n], units, adjustment,
            "amount_currency" if currency else "index", currency, publisher, release_name,
            release, frequency,
        )  # fmt: skip

    return one(0, "goods_export_volume"), one(1, "goods_import_volume")


TRADE_VOLUMES: tuple[TradeVolume, ...] = (
    # November 2026 was in the file on 29 December 2026.
    *_pair(
        ("BOJ_REAL_EXPORTS", "BOJ_REAL_IMPORTS"),
        "boj_trade",
        "JP",
        ("Real exports", "Real imports"),
        ("Real exports of goods", "Real imports of goods"),
        "Index, 2020=100",
        "Bank of Japan",
        "BoJ Real Exports and Real Imports",
        (1, 28),
    ),
    # The trade release comes about five weeks after the month.
    *_pair(
        ("CENSUS_REAL_EXPORTS", "CENSUS_REAL_IMPORTS"),
        "census_trade",
        "US",
        ("realexp", "realimp"),
        ("Real exports of goods, Census basis", "Real imports of goods, Census basis"),
        "Millions of US dollars, chained 2017 prices",
        "U.S. Census Bureau",
        "Census U.S. International Trade in Goods and Services",
        (2, 12),
        currency="USD",
    ),
    # November 2026 was in the file on 29 December 2026.
    *_pair(
        ("DOSM_EXPORT_VOLUME_SA", "DOSM_IMPORT_VOLUME_SA"),
        "dosm",
        "MY",
        ("exports_volume_sa", "imports_volume_sa"),
        ("Export volume index, all goods", "Import volume index, all goods"),
        "Index, 2010=100",
        "Department of Statistics Malaysia",
        "DOSM External Trade Indices",
        (2, 1),
    ),
    # The third quarter of 2026 came out on 15 October 2026.
    *_pair(
        ("SSB_EXPORT_VOLUME", "SSB_IMPORT_VOLUME"),
        "ssb",
        "NO",
        ("2", "1"),
        ("Export volume index, all commodities", "Import volume index, all commodities"),
        "Index, 2000=100",
        "Statistics Norway",
        "SSB External trade in goods, volume and price indices",
        (3, 28),
        frequency="Quarterly",
    ),
    # The third quarter of 2026 came out on 2 December 2026.
    TradeVolume(
        "SSB_GOODS_BALANCE",
        "ssb",
        "NO",
        "sal.vareover",
        "merchandise_trade_balance",
        "Balance of goods, current prices",
        "Millions of national currency",
        "Not Seasonally Adjusted",
        "amount_currency",
        "NOK",
        "Statistics Norway",
        "SSB Balance of payments",
        (5, 10),
        "Quarterly",
    ),
    # November 2026 came out on 23 December 2026.
    TradeVolume(
        "SSB_M3_SA",
        "ssb",
        "NO",
        "01",
        "money_supply",
        "Monetary aggregate M3, all money holders, end of month",
        "Millions of national currency",
        _SA,
        "amount_currency",
        "NOK",
        "Statistics Norway",
        "SSB Monetary aggregates",
        (2, 1),
        "Monthly",
    ),
)
TRADE_VOLUME_BY_ID = {s.id: s for s in TRADE_VOLUMES}
