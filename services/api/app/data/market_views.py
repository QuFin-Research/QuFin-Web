"""What a pack of numbers on one commodity shows (docs/procedures/market-brief.md).

A list of what to look at, not a claim about cause: the brief has to argue that from the numbers.
`gaps` names subjects of docs/gap-notes.csv, so a brief says what QuFin lacks.
"""

from dataclasses import dataclass

from app.data.commodity_ids import PRICE_SERIES as WB_PRICES


@dataclass(frozen=True)
class CommodityView:
    code: str
    name: str
    price: str  # the headline price
    others: tuple[str, ...] = ()  # other prices to read beside it
    balance: tuple[str, ...] = ()  # supply, demand and stocks
    seasonal: tuple[str, ...] = ()  # weekly stocks compared with the same week of earlier years
    spreads: tuple[tuple[str, str], ...] = ()  # first price minus second, same unit
    drivers: tuple[tuple[str, str], ...] = ()  # (indicator, economy)
    positions: str = ""  # its symbol in the positioning catalog
    gaps: tuple[str, ...] = ()


DOLLAR_INDEX = "DTWEXBGS"  # the Federal Reserve's broad, trade-weighted index
_DOLLAR = ("trade_weighted_currency", "USA")
_REAL_YIELD = ("real_yield_10y", "USA")
_CHINA = (("industrial_production", "CHN"), ("real_gdp", "CHN"))
_DAILY_METALS, _DAILY_CROPS = "Daily gold, silver and metal prices", "Daily crop prices"
_CROP_BALANCE = "World crop supply, demand and stocks"
_POSITIONS = "Trader positions in copper and crops"

_OIL_WEEKLY = (
    *("WCESTUS1", "W_EPC0_SAX_YCUOK_MBBL", "WCSSTUS1", "WGTSTUS1", "WDISTUS1", "WCRFPUS2"),
    *("WCRIMUS2", "WCREXUS2", "WPULEUS3", "WRPUPUS2", "WGFUPUS2", "WDIUPUS2"),
)
_OIL_WORLD = (
    *("EIA_WORLD_OIL_SUPPLY", "EIA_WORLD_OIL_DEMAND", "EIA_OECD_OIL_STOCKS"),
    *("EIA_OPEC_CRUDE_OUTPUT", "EIA_OPEC_SPARE_CAPACITY"),
)
_OIL_STOCKS = ("WCESTUS1", "W_EPC0_SAX_YCUOK_MBBL", "WGTSTUS1", "WDISTUS1")
_WTI, _BRENT, _GAS = "DCOILWTICO", "DCOILBRENTEU", "DHHNGSP"


def _oil(code: str, name: str, price: str, other: str) -> CommodityView:
    return CommodityView(
        code,
        name,
        price,
        others=(other,),
        balance=(*_OIL_WORLD, *_OIL_WEEKLY),
        seasonal=_OIL_STOCKS,
        spreads=((_BRENT, _WTI),),
        drivers=(_DOLLAR, *_CHINA),
        positions=code,
        gaps=("US drilling rigs",),
    )


def _world_bank(code: str) -> CommodityView:
    """A commodity QuFin holds only as a World Bank monthly price."""
    series = next(p for p in WB_PRICES if p.id == f"WB_PRICE_{code}")
    metals = {"ALUMINUM", "COPPER", "LEAD", "NICKEL", "TIN", "ZINC", "IRON_ORE"}
    if code in metals:
        gaps: tuple[str, ...] = (
            _DAILY_METALS,
            "Copper and other metal stocks at exchanges",
            *((_POSITIONS,) if code == "COPPER" else ()),
        )
        return CommodityView(code, series.name, series.id, drivers=(_DOLLAR, *_CHINA), gaps=gaps)
    if code == "PLATINUM":
        drivers = (_DOLLAR, _REAL_YIELD)
        return CommodityView(code, series.name, series.id, drivers=drivers, gaps=(_DAILY_METALS,))
    if code == "COAL":
        return CommodityView(code, series.name, series.id, drivers=(_DOLLAR, *_CHINA))
    crops = (_DAILY_CROPS, _CROP_BALANCE, _POSITIONS)
    return CommodityView(code, series.name, series.id, drivers=(_DOLLAR,), gaps=crops)


_FULL = (
    _oil("WTI", "WTI crude oil", _WTI, _BRENT),
    _oil("BRENT", "Brent crude oil", _BRENT, _WTI),
    CommodityView(
        "NATGAS",
        "Natural gas, Henry Hub",
        _GAS,
        others=("WB_PRICE_GAS_EUROPE", "WB_PRICE_LNG_JAPAN"),
        balance=("EIA_GAS_STORAGE",),
        seasonal=("EIA_GAS_STORAGE",),
        positions="NATGAS",
        gaps=("Gas in storage in Europe", "US drilling rigs"),
    ),
    CommodityView(
        "GOLD",
        "Gold",
        "WB_PRICE_GOLD",
        others=("WB_PRICE_SILVER",),
        drivers=(_DOLLAR, _REAL_YIELD),
        positions="XAUUSD",
        gaps=(_DAILY_METALS,),
    ),
    CommodityView(
        "SILVER",
        "Silver",
        "WB_PRICE_SILVER",
        others=("WB_PRICE_GOLD",),
        drivers=(_DOLLAR, _REAL_YIELD, *_CHINA),
        positions="XAGUSD",
        gaps=(_DAILY_METALS,),
    ),
)
_SHOWN = {i for v in _FULL for i in (v.price, *v.others)}
COMMODITY_VIEWS: dict[str, CommodityView] = {
    v.code: v
    for v in (
        *_FULL,
        *(_world_bank(p.id.removeprefix("WB_PRICE_")) for p in WB_PRICES if p.id not in _SHOWN),
    )
}
