"""Series read from the IMF where no national source can be: India, New Zealand and others.

India's own sites did not answer from this machine on 24 Dec 2026 (the Ministry of Statistics and
the Reserve Bank's database time out, the Reserve Bank's site returns 403, data.gov.in's robots.txt
forbids automated access). The Reserve Bank of New Zealand's robots.txt bars AI agents by name, and
Stats NZ's file holds no investment position levels. Replace each with the original producer when
it can be read (rule 16, *Replacing a series*). The IMF's values are in single units of currency.
"""

from dataclasses import dataclass
from typing import Literal

from app.data.imf_outlook_ids import (
    AREAS,
    MEASURES,
    OUTLOOK_FLOW,
    OUTLOOK_IDS,
    OUTLOOK_RELEASE,
)

_STOCK = "Positions build up from past flows and prices."


@dataclass(frozen=True)
class ImfFlowSeries:
    id: str
    country: str  # ISO2
    flow: str
    key: str
    title: str
    units: str
    concept: str
    dimension: Literal["external", "policy", "labour", "inflation", "fiscal"]
    currency: str | None
    cycle: Literal["leading", "lagging"]
    cycle_reason: str
    change: Literal["pct", "diff"]
    release: str
    frequency: Literal["Monthly", "Quarterly", "Annual"]
    unit_kind: str = "amount_currency"
    minus_key: str = ""  # a second series of the same table, taken off period by period
    older: tuple[str, str] = ("", "")  # (table, key) for the periods before this one begins


def _iip(area: str, iso2: str, part: str, code: str, what: str, concept: str) -> ImfFlowSeries:
    return ImfFlowSeries(
        f"IMF_IIP_{part}_{area}",
        iso2,
        "IMF.STA,IIP",
        f"{area}.{code}.USD.Q",
        f"{what}, {area}",
        "U.S. Dollars",
        concept,
        "external",
        "USD",
        "lagging",
        _STOCK,
        "diff" if part == "NET" else "pct",
        "International Investment Position (IMF)",
        "Quarterly",
    )


def _balance(area: str, iso2: str, item: str) -> ImfFlowSeries:
    part, title, concept = {
        "CAB": ("CURRENT_ACCOUNT", "Current account balance", "current_account"),
        "GS": ("TRADE_BALANCE", "Balance on goods and services", "trade_balance"),
    }[item]
    return ImfFlowSeries(
        f"IMF_{part}_{area}",
        iso2,
        "IMF.STA,BOP",
        f"{area}.NETCD_T.{item}.USD.Q",
        f"{title}, {area}",
        "U.S. Dollars",
        concept,
        "external",
        "USD",
        "lagging",
        "Trade and income balances adjust after the cycle has turned.",
        "diff",
        "Balance of Payments (IMF)",
        "Quarterly",
    )


def _reserves(area: str, iso2: str) -> ImfFlowSeries:
    """The reserve template less its gold. China's figures in the IMF's usual table stop in June
    2026 and Hong Kong's in February 2024, while the template runs on. Where both exist they agree
    within 0.05% for China and 0.3% for Hong Kong (one month 1.0%), compared on 26 Dec 2026."""
    return ImfFlowSeries(
        f"IMF_RESERVES_XGOLD_{area}",
        iso2,
        "IMF.STA,IRFCL",
        f"{area}.IRFCLDT1_IRFCL65_USD.S1XS1311.M",
        f"Reserves excluding gold, {area}",
        "U.S. Dollars",
        "fx_reserves",
        "external",
        "USD",
        "lagging",
        _STOCK,
        "pct",
        "International Reserves and Foreign Currency Liquidity (IMF)",
        "Monthly",
        minus_key=f"{area}.IRFCLDT1_IRFCL56_USD.S1XS1311.M",
        older=("IMF.STA,IL,13.0.1", f"{area}.RXF11_REVS.USD.M"),
    )


def _outlook(series_id: str) -> ImfFlowSeries:
    """A year of the World Economic Outlook; `flow_observations` cuts the forecasts off."""
    measure, area = OUTLOOK_IDS[series_id]
    indicator, title, concept, ratio = MEASURES[measure]
    iso2, currency = AREAS[area]
    return ImfFlowSeries(
        series_id,
        iso2,
        OUTLOOK_FLOW,
        f"{area}.{indicator}.A",
        f"{title}{', percent of GDP' if ratio else ''}, {area}",
        "Percent of GDP" if ratio else "National currency",
        concept,
        "fiscal",
        None if ratio else currency,
        "lagging",
        "Fiscal balances and debt follow the cycle (automatic stabilisers).",
        "pct" if measure == "GOVDEBT" else "diff",
        OUTLOOK_RELEASE,
        "Annual",
        unit_kind="ratio" if ratio else "amount_currency",
    )


IMF_FLOW_SERIES: tuple[ImfFlowSeries, ...] = (
    *(_outlook(series_id) for series_id in OUTLOOK_IDS),
    _reserves("CHN", "CN"),
    _reserves("HKG", "HK"),
    ImfFlowSeries(
        "IMF_PPI_CHE",
        "CH",
        "IMF.STA,PPI",
        "CHE.PPI.IX.M",
        "Producer prices, all items, CHE",
        "Index, 2010=100",
        "producer_prices",
        "inflation",
        None,
        "leading",
        "Producer prices feed through to consumer prices.",
        "pct",
        "Producer Price Index (IMF)",
        "Monthly",
        unit_kind="index",
    ),
    # 26 Dec 2026. Mexico and Norway: the IMF reaches back to 1979 and 1975 and was a quarter
    # ahead of the OECD, whose tables begin in 2006 and 2005. The OECD has no Hong Kong or Malaysia.
    _balance("HKG", "HK", "CAB"),
    _balance("HKG", "HK", "GS"),
    _balance("MYS", "MY", "CAB"),
    _balance("MEX", "MX", "CAB"),
    _balance("MEX", "MX", "GS"),
    _balance("NOR", "NO", "GS"),
    _balance("ZAF", "ZA", "GS"),  # a quarter ahead of the OECD on 26 Dec 2026
    ImfFlowSeries(
        "IMF_BROAD_MONEY_MYS",
        "MY",
        "IMF.STA,MFS_MA",
        "MYS.BM_MAI.XDC.M",
        "Broad money, end of period, MYS",
        "Malaysian Ringgit",
        "money_supply",
        "policy",
        "MYR",
        "leading",
        "Money growth feeds spending and prices with a lag.",
        "pct",
        "Monetary and Financial Statistics (IMF)",
        "Monthly",
    ),
    ImfFlowSeries(
        "IMF_EMPLOYMENT_ZAF",
        "ZA",
        "IMF.STA,LS",
        "ZAF.E.PE.Q",
        "Employment, persons, ZAF",
        "Persons",
        "employment",
        "labour",
        None,
        "lagging",
        "Employers hire and fire after output has already turned.",
        "pct",
        "Labor Statistics (IMF)",
        "Quarterly",
        unit_kind="count",
    ),
    *(
        _iip(area, iso2, part, code, what, concept)
        for area, iso2 in (
            ("IND", "IN"),
            ("NZL", "NZ"),
            # 26 Dec 2026, main currencies without a position: the IMF republishes each country's
            # own report.
            ("CHN", "CN"),
            ("HKG", "HK"),
            ("KOR", "KR"),
            ("MEX", "MX"),
            ("BRA", "BR"),
            ("ZAF", "ZA"),
            ("MYS", "MY"),
        )
        for part, code, what, concept in (
            (
                "NET",
                "NETAL_P.NIIP",
                "Net international investment position",
                "net_international_investment_position",
            ),
            (
                "ASSETS",
                "A_P.IIP",
                "International investment position, total assets",
                "external_assets",
            ),
            (
                "LIABILITIES",
                "L_P.IIP",
                "International investment position, total liabilities",
                "external_liabilities",
            ),
        )
    ),
    ImfFlowSeries(
        "IMF_BROAD_MONEY_NZL",
        "NZ",
        "IMF.STA,MFS_MA",
        "NZL.BM_MAI.XDC.M",
        "Broad money, end of period, NZL",
        "New Zealand Dollars",
        "money_supply",
        "policy",
        "NZD",
        "leading",
        "Money growth feeds spending and prices with a lag.",
        "pct",
        "Monetary and Financial Statistics (IMF)",
        "Monthly",
    ),
)
IMF_FLOW_BY_ID = {s.id: s for s in IMF_FLOW_SERIES}
