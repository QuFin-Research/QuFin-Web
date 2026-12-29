"""Mexican series from the Bank of Mexico's Economic Information System (read 29 Dec 2026).

The bank also carries figures of the statistics office (INEGI) and the finance ministry; the
publisher of each series names both. Its producer price tables stop in June 2011, when INEGI took
price indexes over, and its 10-year bond series has no figure for 66 months since 2001.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

BANXICO_COUNTRY = "MX"
BANXICO = "Bank of Mexico"
INEGI_BANXICO = "INEGI; Bank of Mexico"
SHCP_BANXICO = "Ministry of Finance, Mexico; Bank of Mexico"


def _weekday(day: date) -> date:
    while day.weekday() > 4:
        day += timedelta(days=1)
    return day


def _later(period: date, months: int, day: int) -> date:
    month = period.month - 1 + months
    return _weekday(date(period.year + month // 12, month % 12 + 1, day))


def cpi_release(period: date) -> date:
    """Prices come out in the second week of the next month: dated the 12th or the next weekday."""
    return _later(period, 1, 12)


def two_months_later(period: date) -> date:
    """Loans and public finances come out around the end of the next month (October was held and
    November was not on 29 December 2026): dated the 10th of the second month after."""
    return _later(period, 2, 10)


def survey_release(period: date) -> date:
    """October's factory survey was held on 29 December 2026: dated the 1st of the third month."""
    return _later(period, 3, 1)


def next_weekday(period: date) -> date:
    return _weekday(period + timedelta(days=1))


@dataclass(frozen=True)
class BanxicoSeries:
    id: str
    code: str
    title: str
    units: str
    concept: str
    dimension: Literal["inflation", "policy", "markets", "fiscal"]
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    unit_kind: Literal["index", "amount_currency", "rate_percent"]
    publisher: str
    release_name: str
    release: Callable[[date], date]
    frequency: Literal["Daily", "Monthly"] = "Monthly"
    currency: str | None = None
    change: Literal["pct", "diff"] = "pct"
    year_to_date: bool = False  # published as a running total for the year
    adjustment: str = "Not Seasonally Adjusted"


_CPI_UNITS = "Index, second half of July 2018=100"

BANXICO_SERIES: tuple[BanxicoSeries, ...] = (
    BanxicoSeries(
        "BANXICO_CORE_CPI",
        "SP74625",
        "Consumer price index of Mexico: core",
        _CPI_UNITS,
        "core_consumer_prices",
        "inflation",
        "lagging",
        "Prices follow activity with a lag.",
        "index",
        INEGI_BANXICO,
        "INEGI Consumer Price Index",
        cpi_release,
    ),
    BanxicoSeries(
        "BANXICO_SERVICES_CPI",
        "SP74628",
        "Consumer price index of Mexico: core services",
        _CPI_UNITS,
        "services_prices",
        "inflation",
        "lagging",
        "Services prices follow wages and demand with a lag.",
        "index",
        INEGI_BANXICO,
        "INEGI Consumer Price Index",
        cpi_release,
    ),
    BanxicoSeries(
        "BANXICO_BUSINESS_LOANS",
        "SF235708",
        "Performing loans of commercial banks to firms and the self-employed, Mexico",
        "Millions of national currency units",
        "business_loans",
        "policy",
        "lagging",
        "Bank loans to companies keep growing late into an upturn.",
        "amount_currency",
        BANXICO,
        "Banxico Monetary Aggregates and Financial Activity",
        two_months_later,
        currency="MXN",
    ),
    BanxicoSeries(
        "BANXICO_CONSUMER_CREDIT",
        "SF235706",
        "Performing consumer loans of commercial banks, Mexico",
        "Millions of national currency units",
        "consumer_credit",
        "policy",
        "lagging",
        "Household borrowing follows income and confidence.",
        "amount_currency",
        BANXICO,
        "Banxico Monetary Aggregates and Financial Activity",
        two_months_later,
        currency="MXN",
    ),
    BanxicoSeries(
        "BANXICO_YIELD_2Y",
        "SF349889",
        "Mexican government 2-year bill (Cetes), yield on the secondary market",
        "Percent per annum",
        "yield_2y",
        "markets",
        "leading",
        "Bond yields price expected growth and policy before they show in the data.",
        "rate_percent",
        BANXICO,
        "Banxico prices of sovereign securities",
        next_weekday,
        frequency="Daily",
        change="diff",
    ),
    BanxicoSeries(
        "BANXICO_UNIT_LABOUR_COST",
        "SL11451",
        "Unit labour cost per person employed in Mexican manufacturing",
        "Index, 2018=100",
        "unit_labour_costs",
        "inflation",
        "lagging",
        "Labour costs per unit of output follow the cycle with a lag.",
        "index",
        INEGI_BANXICO,
        "Banxico compensation and productivity",
        survey_release,
    ),
    BanxicoSeries(
        "BANXICO_FACTORY_PAY",
        "SL11453",
        "Nominal compensation per person employed in Mexican manufacturing",
        "Index, 2018=100",
        "employment_cost_index",
        "inflation",
        "lagging",
        "Pay follows the labour market with a lag.",
        "index",
        INEGI_BANXICO,
        "Banxico compensation and productivity",
        survey_release,
    ),
    # The financial cost line of public spending. Interest on domestic debt alone is SG268.
    BanxicoSeries(
        "BANXICO_DEBT_INTEREST",
        "SG5",
        "Financial cost of the Mexican public sector, month by month",
        "Millions of national currency units",
        "government_interest_expense",
        "fiscal",
        "lagging",
        "Interest costs follow past borrowing and rates.",
        "amount_currency",
        SHCP_BANXICO,
        "SHCP public finances",
        two_months_later,
        currency="MXN",
        year_to_date=True,
    ),
)
BANXICO_BY_ID = {s.id: s for s in BANXICO_SERIES}
