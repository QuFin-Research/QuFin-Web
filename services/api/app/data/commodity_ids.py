"""Commodity fundamentals (EIA) and monthly commodity prices (World Bank "Pink Sheet").

Three groups, chosen on 26 Dec 2026:

- US natural gas in storage, weekly (EIA Weekly Natural Gas Storage Report).
- The world oil balance, monthly (EIA Short-Term Energy Outlook, STEO): supply, consumption,
  stocks in advanced economies, OPEC's output and its spare capacity. The STEO file runs to the
  end of the next year. Only months that had ended when the outlook was published are kept
  (`steo_release`), so a forecast is never stored as a fact. The latest months are the
  EIA's own estimates and are revised.
- Monthly average prices of metals, crops, gas and coal, in US dollars (World Bank).

They are filed under the US like the oil prices QuFin already holds: they are prices and balances
of a world market, so the coverage matrix never counts them as a gap for a country.
"""

from dataclasses import dataclass
from datetime import date
from typing import Literal

COMMODITY_COUNTRY = "US"
STEO = "Short-Term Energy Outlook"
GAS_STORAGE = "Weekly Natural Gas Storage Report"
PINK_SHEET = "Commodity Price Data (The Pink Sheet)"

type Cycle = Literal["leading", "coincident", "lagging"]


@dataclass(frozen=True)
class EnergySeries:
    id: str
    route: str  # the id the EIA API knows it by
    title: str
    units: str  # as shown
    raw_units: str  # as the API states them: a change of unit stops the load
    frequency: Literal["Weekly", "Monthly"]
    release: str
    concept: str
    name: str
    explanation: str
    cycle: Cycle
    cycle_reason: str
    change: Literal["pct", "diff"] = "pct"


ENERGY_SERIES: tuple[EnergySeries, ...] = (
    EnergySeries(
        "EIA_GAS_STORAGE",
        "NG.NW2_EPG0_SWO_R48_BCF.W",
        "Working gas in underground storage, Lower 48 states",
        "Billion Cubic Feet",
        "BCF",
        "Weekly",
        GAS_STORAGE,
        "natural_gas_storage",
        "Natural Gas in Storage",
        "Gas held underground in the US; it fills in summer and empties in winter, and a level "
        "below normal supports prices.",
        "lagging",
        "Stocks are what is left after supply and demand have met.",
    ),
    EnergySeries(
        "EIA_WORLD_OIL_SUPPLY",
        "STEO.PAPR_WORLD.M",
        "World petroleum and other liquids production",
        "Million Barrels per Day",
        "million barrels per day",
        "Monthly",
        STEO,
        "world_oil_supply",
        "World Oil Supply",
        "All the oil and other liquid fuels the world produces each day.",
        "lagging",
        "Production responds to prices with a lag.",
    ),
    EnergySeries(
        "EIA_WORLD_OIL_DEMAND",
        "STEO.PATC_WORLD.M",
        "World petroleum and other liquids consumption",
        "Million Barrels per Day",
        "million barrels per day",
        "Monthly",
        STEO,
        "world_oil_demand",
        "World Oil Demand",
        "All the oil and other liquid fuels the world uses each day; supply above demand builds "
        "stocks and weighs on prices.",
        "coincident",
        "Fuel use moves with current activity.",
    ),
    EnergySeries(
        "EIA_OECD_OIL_STOCKS",
        "STEO.PASC_OECD_T3.M",
        "OECD commercial crude oil and other liquids inventories, end of month",
        "Million Barrels",
        "million barrels, end-of-period",
        "Monthly",
        STEO,
        "oecd_oil_stocks",
        "OECD Oil Stocks",
        "Oil held by companies in advanced economies at the end of the month: the cushion the "
        "market watches.",
        "lagging",
        "Stocks are what is left after supply and demand have met.",
    ),
    EnergySeries(
        "EIA_OPEC_SPARE_CAPACITY",
        "STEO.COPS_OPEC.M",
        "OPEC spare crude oil production capacity",
        "Million Barrels per Day",
        "million barrels per day",
        "Monthly",
        STEO,
        "opec_spare_capacity",
        "OPEC Spare Capacity",
        "Extra crude OPEC could bring to market quickly; when it is small, a supply shock moves "
        "prices more.",
        "lagging",
        "Spare capacity changes when OPEC changes output, after prices have moved.",
        "diff",  # can be close to zero, where a percent change means nothing
    ),
    EnergySeries(
        "EIA_OPEC_CRUDE_OUTPUT",
        "STEO.COPR_OPEC.M",
        "OPEC crude oil production",
        "Million Barrels per Day",
        "million barrels per day",
        "Monthly",
        STEO,
        "opec_crude_production",
        "OPEC Crude Oil Production",
        "Crude oil OPEC members pump each day; cuts support prices and increases weigh on them.",
        "lagging",
        "OPEC changes output after prices have moved.",
    ),
)
ENERGY_BY_ID = {s.id: s for s in ENERGY_SERIES}


@dataclass(frozen=True)
class PriceSeries:
    id: str
    column: str  # the heading in the file
    unit: str  # the unit under the heading: a change of unit stops the load
    title: str
    units: str
    concept: str
    name: str
    explanation: str
    # Months the publisher's description says the grade, place or source of the price changed.
    breaks: tuple[tuple[date, str], ...] = ()
    # Older months in the file are another measure in another unit.
    first: date | None = None


_TONNE = ("$/mt", "US Dollars per Metric Ton")
_OUNCE = ("$/troy oz", "US Dollars per Troy Ounce")
_KILO = ("$/kg", "US Dollars per Kilogram")
_HEAT = ("$/mmbtu", "US Dollars per Million British Thermal Units")
_CASH = "Settlement price from 2005, cash price before."

PRICE_SERIES: tuple[PriceSeries, ...] = (
    PriceSeries(
        "WB_PRICE_COPPER",
        "Copper",
        _TONNE[0],
        "Copper, grade A, London Metal Exchange settlement price, monthly average",
        _TONNE[1],
        "copper_price",
        "Copper",
        "Used in building, power and electronics, so its price follows world industry.",
    ),
    PriceSeries(
        "WB_PRICE_ALUMINUM",
        "Aluminum",
        _TONNE[0],
        "Aluminum, London Metal Exchange settlement price, monthly average",
        _TONNE[1],
        "aluminum_price",
        "Aluminum",
        "Light metal for cars, planes and packaging; power costs drive its supply.",
        ((date(2005, 1, 1), _CASH),),
    ),
    PriceSeries(
        "WB_PRICE_NICKEL",
        "Nickel",
        _TONNE[0],
        "Nickel, London Metal Exchange settlement price, monthly average",
        _TONNE[1],
        "nickel_price",
        "Nickel",
        "Used in stainless steel and batteries.",
        ((date(2005, 1, 1), _CASH),),
    ),
    PriceSeries(
        "WB_PRICE_ZINC",
        "Zinc",
        _TONNE[0],
        "Zinc, high grade, London Metal Exchange settlement price, monthly average",
        _TONNE[1],
        "zinc_price",
        "Zinc",
        "Used to protect steel from rust, so it follows construction and cars.",
        ((date(1990, 4, 1), "High grade settlement price; special high grade cash price before."),),
    ),
    PriceSeries(
        "WB_PRICE_LEAD",
        "Lead",
        _TONNE[0],
        "Lead, refined, London Metal Exchange settlement price, monthly average",
        _TONNE[1],
        "lead_price",
        "Lead",
        "Used mostly in vehicle and backup batteries.",
    ),
    PriceSeries(
        "WB_PRICE_TIN",
        "Tin",
        _TONNE[0],
        "Tin, refined, London Metal Exchange settlement price, monthly average",
        _TONNE[1],
        "tin_price",
        "Tin",
        "Used in solder, so it follows electronics.",
    ),
    PriceSeries(
        "WB_PRICE_IRON_ORE",
        "Iron ore, cfr spot",
        "$/dmtu",
        "Iron ore fines, 62% iron, delivered to China, spot price, monthly average",
        "US Dollars per Dry Metric Ton",
        "iron_ore_price",
        "Iron Ore",
        "The main input for steel; China buys most of it.",
        ((date(2008, 12, 1), "Spot price, 62% iron; 63.5% iron before."),),
        date(2006, 1, 1),
    ),
    PriceSeries(
        "WB_PRICE_GOLD",
        "Gold",
        _OUNCE[0],
        "Gold, spot, monthly average of daily prices",
        _OUNCE[1],
        "gold_price",
        "Gold",
        "A store of value; it tends to gain when real interest rates or the dollar fall.",
        ((date(2025, 6, 1), "Average of spot prices; London afternoon fixing before."),),
    ),
    PriceSeries(
        "WB_PRICE_SILVER",
        "Silver",
        _OUNCE[0],
        "Silver, London afternoon fixing, monthly average",
        _OUNCE[1],
        "silver_price",
        "Silver",
        "Part precious metal, part industrial metal.",
    ),
    PriceSeries(
        "WB_PRICE_PLATINUM",
        "Platinum",
        _OUNCE[0],
        "Platinum, spot, monthly average of daily prices",
        _OUNCE[1],
        "platinum_price",
        "Platinum",
        "Used in vehicle exhaust filters and jewellery; most of it comes from South Africa.",
        ((date(2025, 6, 1), "Average of spot prices; London afternoon fixing before."),),
    ),
    PriceSeries(
        "WB_PRICE_MAIZE",
        "Maize",
        _TONNE[0],
        "Maize (corn), US no. 2 yellow, US Gulf ports, monthly average",
        _TONNE[1],
        "corn_price",
        "Corn (Maize)",
        "Animal feed and fuel ethanol; weather in the US and Brazil moves it.",
    ),
    PriceSeries(
        "WB_PRICE_WHEAT",
        "Wheat, US HRW",
        _TONNE[0],
        "Wheat, US hard red winter, US Gulf export price, monthly average",
        _TONNE[1],
        "wheat_price",
        "Wheat",
        "A staple food; weather and Black Sea exports move it.",
        ((date(2020, 7, 1), "No. 2 grade; no. 1 ordinary protein before."),),
    ),
    PriceSeries(
        "WB_PRICE_SOYBEANS",
        "Soybeans",
        _TONNE[0],
        "Soybeans, US, US Gulf export price, monthly average",
        _TONNE[1],
        "soybean_price",
        "Soybeans",
        "Animal feed and cooking oil; China is the largest buyer.",
        (
            (date(2007, 12, 1), "US no. 2 yellow, delivered Rotterdam; nearest forward before."),
            (date(2021, 1, 1), "US Gulf yellow no. 2, delivered Rotterdam; earlier grade before."),
            (date(2025, 1, 1), "Price at US Gulf ports; delivered Rotterdam before."),
        ),
    ),
    PriceSeries(
        "WB_PRICE_RICE",
        "Rice, Thai 5%",
        _TONNE[0],
        "Rice, Thai 5% broken, Bangkok export price, monthly average",
        _TONNE[1],
        "rice_price",
        "Rice",
        "The staple food of Asia; export limits by big producers move it.",
    ),
    PriceSeries(
        "WB_PRICE_PALM_OIL",
        "Palm oil",
        _TONNE[0],
        "Palm oil, Malaysia, export price, monthly average",
        _TONNE[1],
        "palm_oil_price",
        "Palm Oil",
        "The most used cooking oil; Indonesia and Malaysia supply most of it.",
        (
            (date(2001, 12, 1), "Refined oil, delivered Rotterdam; 5% bulk oil before."),
            (date(2021, 1, 1), "Refined oil at Malaysian ports; delivered Rotterdam before."),
            (date(2024, 11, 1), "5% bulk oil, delivered to north-west Europe."),
            (date(2025, 2, 1), "Crude palm oil, delivered at place."),
            (date(2026, 1, 1), "Refined oil, average export price at port."),
        ),
    ),
    PriceSeries(
        "WB_PRICE_SUGAR",
        "Sugar, world",
        _KILO[0],
        "Sugar, raw, International Sugar Agreement daily price, monthly average",
        _KILO[1],
        "sugar_price",
        "Sugar",
        "Brazil and India supply most exports; high oil prices turn cane into fuel instead.",
    ),
    PriceSeries(
        "WB_PRICE_COFFEE",
        "Coffee, Arabica",
        _KILO[0],
        "Coffee, other mild Arabicas, International Coffee Organization price, monthly average",
        _KILO[1],
        "coffee_price",
        "Coffee (Arabica)",
        "Weather in Brazil and Colombia moves it.",
    ),
    PriceSeries(
        "WB_PRICE_COCOA",
        "Cocoa",
        _KILO[0],
        "Cocoa, International Cocoa Organization daily price, monthly average",
        _KILO[1],
        "cocoa_price",
        "Cocoa",
        "Most cocoa comes from West Africa, so crops there move it.",
    ),
    PriceSeries(
        "WB_PRICE_COTTON",
        "Cotton, A Index",
        _KILO[0],
        "Cotton, Cotlook A index, monthly average",
        _KILO[1],
        "cotton_price",
        "Cotton",
        "Raw material for clothes; it follows textile demand and US and Indian crops.",
        ((date(2006, 1, 1), "Delivered to the Far East; to northern Europe before."),),
    ),
    PriceSeries(
        "WB_PRICE_RUBBER",
        "Rubber, RSS3",
        _KILO[0],
        "Natural rubber, Asia, RSS3 grade, Singapore futures, monthly average",
        _KILO[1],
        "rubber_price",
        "Natural Rubber",
        "Used mostly in tyres, so it follows car making and Chinese demand.",
        (
            (date(2000, 1, 1), "Singapore RSS1 grade; Malaysian RSS1 before."),
            (date(2004, 1, 1), "Singapore RSS3 grade, nearby futures contract; RSS1 before."),
        ),
    ),
    PriceSeries(
        "WB_PRICE_GAS_EUROPE",
        "Natural gas, Europe",
        _HEAT[0],
        "Natural gas, Europe, Dutch TTF hub price, monthly average",
        _HEAT[1],
        "natural_gas_price_europe",
        "Natural Gas (Europe)",
        "Drives power and factory costs in Europe, so it matters for the euro.",
        (
            (date(2000, 6, 1), "Average import price without the United Kingdom."),
            (date(2010, 4, 1), "Import price with a spot price part, United Kingdom included."),
            (date(2015, 4, 1), "Dutch TTF hub price; average import price before."),
        ),
    ),
    PriceSeries(
        "WB_PRICE_LNG_JAPAN",
        "Liquefied natural gas, Japan",
        _HEAT[0],
        "Liquefied natural gas, Japan, import price, monthly average",
        _HEAT[1],
        "lng_price_japan",
        "Liquefied Natural Gas (Japan)",
        "What Japan pays for shipped gas, which can weigh on the yen; newest two months are "
        "estimates.",
    ),
    PriceSeries(
        "WB_PRICE_COAL",
        "Coal, Australian",
        _TONNE[0],
        "Coal, Australia, Newcastle thermal coal, monthly average",
        _TONNE[1],
        "coal_price",
        "Coal (Australia)",
        "Used mostly in Asian power plants; one of Australia's main exports.",
        (
            (date(2002, 1, 1), "6,300 kcal/kg grade; 6,667 kcal/kg before."),
            (date(2015, 1, 1), "6,000 kcal/kg spot price; 6,300 kcal/kg before."),
            (date(2022, 2, 1), "Futures price; spot price before."),
        ),
    ),
)
PRICE_BY_ID = {s.id: s for s in PRICE_SERIES}

# What a reader has to know before using the number.
COMMODITY_CAUTIONS: dict[str, str] = {
    **{
        e.id: "from the EIA's monthly outlook: the newest months are its estimates and get revised"
        for e in ENERGY_SERIES
        if e.release == STEO
    },
    **{
        p.id: "not one price throughout: "
        + "; ".join(f"from {day:%b %Y}: {what}" for day, what in p.breaks)
        for p in PRICE_SERIES
        if p.breaks
    },
}
