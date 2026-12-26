"""Japan Ministry of Finance series (original producer, Public Data License 1.0, rule 7)."""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal, cast

MOF_COUNTRY = "JP"


@dataclass(frozen=True)
class MofSeries:
    id: str
    column: str  # the maturity column of the JGB interest-rate table
    frequency: Literal["Daily", "Monthly", "Quarterly"]
    title: str
    units: str
    concept: str
    dimension: Literal["policy", "external"]
    unit_kind: str
    cycle: Literal["leading", "coincident", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]
    release_name: str
    kind: Literal["jgb", "iip", "bop"] = "jgb"
    currency: str | None = None
    adjustment: str = "Not Seasonally Adjusted"
    # The Bank of Japan's series of the same measure, for the periods before the Ministry's file.
    earlier: str | None = None


MOF_SERIES: tuple[MofSeries, ...] = (
    MofSeries(
        "MOF_JGB_2Y",
        "2Y",
        "Daily",
        "Japanese government bond benchmark yield, 2-year (interest rate table)",
        "Percent per annum",
        "yield_2y",
        "policy",
        "rate_percent",
        "leading",
        "The 2-year yield prices the expected policy path ahead of the data.",
        "diff",
        "MoF JGB interest rates",
    ),
    MofSeries(
        "MOF_JGB_10Y",
        "10Y",
        "Daily",
        "Japanese government bond benchmark yield, 10-year (interest rate table)",
        "Percent per annum",
        "yield_10y",
        "policy",
        "rate_percent",
        "leading",
        "Bond yields price expected growth and policy before they show in the data.",
        "diff",
        "MoF JGB interest rates",
    ),
    # The quarterly estimate of Japan's international investment position (billions of yen,
    # unadjusted stocks), end of March 2015 to end of September 2026 on 16 Dec 2026. The
    # Ministry's file starts in 2015; the Bank of Japan holds 2014 too (`earlier`), equal to the
    # Ministry in all 47 shared quarters (25 Dec 2026). Assets less liabilities equals the net
    # position in every quarter.
    *(
        MofSeries(
            f"MOF_IIP_{code}",
            sheet,
            "Quarterly",
            f"International investment position of Japan, {label}, quarterly estimate",
            "Billions of Yen",
            concept,
            "external",
            "amount_currency",
            "lagging",
            "What a country owes abroad builds up slowly and follows the cycle.",
            cast(Literal["pct", "diff"], change),
            "MoF international investment position",
            kind="iip",
            currency="JPY",
            earlier=earlier,
        )
        for code, sheet, label, concept, change, earlier in (
            ("NET", "Net", "net", "net_international_investment_position", "diff", "BPBP6PN9"),
            ("ASSETS", "Assets", "total assets", "external_assets", "pct", "BPBP6PA9"),
            ("LIAB", "Liabilities", "total liabilities", "external_liabilities", "pct", "BPBP6PL9"),
        )
    ),
    # Balance of payments, seasonally adjusted, monthly from January 1996 (100 million yen): the
    # Ministry's table 6s-a-2; the goods and services balance is CSV column 5 (column F).
    # 1990 to 1995 come from the Bank of Japan's discontinued table on the previous manual.
    MofSeries(
        "MOF_BOP_TRADE_SA",
        "5",
        "Monthly",
        "Balance of payments of Japan: goods and services balance, seasonally adjusted",
        "100 Millions of Yen",
        "trade_balance",
        "external",
        "amount_currency",
        "lagging",
        "A balance: it crosses zero, so its change is in points of its own unit.",
        "diff",
        "MoF balance of payments",
        kind="bop",
        currency="JPY",
        adjustment="Seasonally Adjusted",
        earlier="BPBPAYATSX12",
    ),
)
MOF_BY_ID = {s.id: s for s in MOF_SERIES}


def bop_release(period: date) -> date:
    """A month's balance of payments (preliminary) comes about five weeks later (September on 9
    November, November on 12 January): dated the 12th of the second month after, or the next
    business day, erring late."""
    month = period.month + 2
    day = date(period.year + (month - 1) // 12, (month - 1) % 12 + 1, 12)
    while day.weekday() > 4:
        day += timedelta(days=1)
    return day


def iip_release(period: date) -> date:
    """The quarterly estimate comes with the external debt statistics about eight weeks after the
    quarter (September on 8 December): dated the 10th of the third month after the quarter's last
    month (a quarter is dated by its first month), or the next business day."""
    month = period.month + 5  # quarter-end month is period.month + 2; release three months on
    year = period.year + (month - 1) // 12
    day = date(year, (month - 1) % 12 + 1, 10)
    while day.weekday() > 4:
        day += timedelta(days=1)
    return day


def next_business_day(day: date) -> date:
    """The table is updated at the close of the day it shows; dated the next business day (the
    Ministry's Japanese holidays are not tracked, so a holiday errs late, rule 9)."""
    day += timedelta(days=1)
    while day.weekday() > 4:
        day += timedelta(days=1)
    return day
