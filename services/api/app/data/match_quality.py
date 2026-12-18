"""How closely a country's series matches the shared indicator it sits under (rule 39).

Every series is collected for its own country's history whatever its definition (rule 37, and the
owner's decision of 17 Dec 2026: collect broadly, compare on what is available and common). The
match tells the comparison studio and the gap sheet how far it can be set beside other countries':

DIRECT       the same measure under the same definition, officially published.
CLOSE_PROXY  the same idea with a different scope, coverage, unit basis or survey; usable across
             countries only when the user opts in, with the difference shown.
WEAK_PROXY   a different measure that stands in for the idea (a price index for a sales count):
             scored against the country's own history, never drawn against other countries.

A pair with no acceptable series is a GAP in the coverage matrix, not an entry here. A series not
listed is DIRECT, so every entry below is a decision with a reason.
"""

from dataclasses import dataclass
from typing import Literal

MatchQuality = Literal["DIRECT", "CLOSE_PROXY", "WEAK_PROXY", "GAP"]
MATCH_ORDER: tuple[MatchQuality, ...] = ("DIRECT", "CLOSE_PROXY", "WEAK_PROXY", "GAP")


@dataclass(frozen=True)
class Match:
    quality: MatchQuality
    note: str


DIRECT_MATCH = Match("DIRECT", "")


def _close(note: str) -> Match:
    return Match("CLOSE_PROXY", note)


def _weak(note: str) -> Match:
    return Match("WEAK_PROXY", note)


# The shared indicator each weak proxy stands in for. The gap stays a GAP in the matrix (rule 37);
# its note names the proxy so the pair is not mistaken for a missing one.
PROXY_FOR: dict[str, tuple[str, str]] = {
    "STATCAN_NEW_HOUSING_PRICES": ("CA", "new_home_sales"),
    "STATCAN_COMMERCIAL_CONSTRUCTION_PRICES": ("CA", "commercial_property_prices"),
    "STATCAN_RAW_MATERIALS_PRICES": ("CA", "producer_prices"),
}

MATCHES: dict[str, Match] = {
    # Canada (Statistics Canada, Bank of Canada), against the US or euro-area series
    "STATCAN_ULC": _close("Business sector; the US series is manufacturing only."),
    "STATCAN_CORPORATE_PROFITS": _close("Before tax; the US series is after tax with adjustments."),
    "STATCAN_BUDGET_BALANCE": _close(
        "Central government only; the US series is the whole federal."
    ),
    "STATCAN_GOVERNMENT_DEBT": _close("General government, all levels; the US series is federal."),
    "STATCAN_RETAIL_SALES": _close("Retail trade only; the US series includes food services."),
    "STATCAN_CONSUMER_CREDIT": _close(
        "Household non-mortgage loans; the US series is consumer credit."
    ),
    "STATCAN_BUSINESS_LOANS": _close("Chartered banks' non-mortgage loans to companies, not C&I."),
    "STATCAN_BUILDING_PERMITS": _close("Value in dollars; the US series counts permits."),
    "STATCAN_COMPENSATION_PER_HOUR": _close(
        "Compensation per hour worked (changing job mix); the US series is the fixed-mix "
        "employment cost index."
    ),
    "STATCAN_HOUSEHOLD_INCOME": _close("Disposable income, after tax; the US series is pre-tax."),
    "STATCAN_AUTO_SALES": _close("New vehicles only and not seasonally adjusted."),
    "STATCAN_JOB_VACANCIES": _close("Job Vacancy and Wage Survey; the US series is JOLTS."),
    "STATCAN_IPPI": _close("Industrial product prices; scope differs from Eurostat's and BLS's."),
    # Weak proxies: a different measure for an indicator Canada has no series for
    "STATCAN_NEW_HOUSING_PRICES": _weak("New home prices, not sales; proxy for new_home_sales."),
    "STATCAN_COMMERCIAL_CONSTRUCTION_PRICES": _weak(
        "Construction costs of commercial buildings, not property values; proxy for "
        "commercial_property_prices."
    ),
    "STATCAN_RAW_MATERIALS_PRICES": _weak(
        "Input prices paid by producers, not the prices they receive; proxy for producer_prices."
    ),
    # United States and euro area series merged under one concept on 16 Dec 2026
    "ESTAT_EA_HHCONS": _close("Quarterly, in euro; the US series is monthly real PCE."),
    "ESTAT_EA_SERV": _close("HICP services; the US series is CPI services."),
    "STLFSI4": _close("St. Louis Fed index; the euro area's is the ECB's composite (CISS)."),
    "PPIIDC": _close(
        "Industrial commodities incl. energy fuels; Eurostat's covers mining to utilities."
    ),
    "CE16OV": _close(
        "Household survey count of employed persons; the euro area's is national accounts."
    ),
    "RRSFS": _close("Sales deflated by the CPI; Eurostat's is a volume index."),
}


_AU_NOTES: dict[str, tuple[bool, str]] = {  # series id: (weak, note)
    "ABS_JOB_VACANCIES": (False, "ABS vacancy survey, seasonally adjusted; the US is JOLTS."),
    "ABS_WAGE_PRICE_INDEX": (False, "Hourly pay excluding bonuses at a fixed job mix."),
    "ABS_TRADE_BALANCE": (False, "Quarterly balance on goods and services; the US is monthly."),
    "ABS_IIP_ASSETS": (False, "ABS sign convention: foreign assets are shown negative."),
    "ABS_IIP_LIABILITIES": (False, "Total foreign liabilities; same measure as other countries."),
    "ABS_NET_IIP": (
        False,
        "ABS sign: positive is a net foreign liability (assets minus liabilities elsewhere).",
    ),
    "ABS_CORPORATE_PROFITS": (False, "Gross operating profits before tax; the US is after tax."),
    "ABS_WHOLESALE_SALES": (False, "Quarterly business survey; the US series is monthly."),
    "ABS_HOUSING_STARTS": (False, "Quarterly, not seasonally adjusted; the US is monthly."),
    "ABS_BUILDING_APPROVALS": (False, "Dwelling units approved, not seasonally adjusted."),
    "ABS_RETAIL_TURNOVER": (False, "Retail turnover, including cafes and takeaway food."),
    "ABS_HOUSEHOLD_CONSUMPTION": (False, "Quarterly; the US series is monthly real PCE."),
    "ABS_PRODUCER_PRICES": (False, "Final demand excluding exports."),
    "ABS_TRIMMED_MEAN": (
        False,
        "Annual change only: quarterly to Mar 2025, complete monthly CPI from Apr 2025 (the "
        "ABS says the two are not expected to align exactly); trimmed mean, not the US core.",
    ),
    "ABS_SERVICES_CPI": (
        False,
        "Annual change only (three ABS products joined on the ABS's own % change).",
    ),
    "ABS_MANUFACTURING_PPI": (
        False,
        "Manufacturing output prices only; the US series covers all industrial producers.",
    ),
    "ABS_MANUFACTURING_OUTPUT": (
        True,
        "Manufacturing value added only, quarterly. Industrial production also covers mining "
        "and utilities; the ABS has no monthly index, and adding industries would be a "
        "derived series.",
    ),
    "ABS_MINING_OUTPUT": (
        True,
        "Mining value added only, quarterly. Industrial production also covers manufacturing "
        "and utilities; the ABS has no monthly index, and adding industries would be a "
        "derived series.",
    ),
    "ABS_COMPENSATION_OF_EMPLOYEES": (
        True,
        "Labour income only (wages, salaries and employers' contributions). Household "
        "disposable income is not in the ABS data API.",
    ),
    "ABS_GFS_NET_LENDING": (
        False,
        "Commonwealth net lending/borrowing, annual, accrual basis (financial years); the US "
        "series is the monthly cash balance.",
    ),
    "ABS_GFS_INTEREST_EXPENSE": (
        False,
        "Commonwealth interest expenses, annual, excluding interest on defined benefit "
        "superannuation; the US series is monthly interest on the public debt.",
    ),
    "ABS_GFS_GROSS_DEBT": (
        False,
        "Commonwealth debt securities plus loans as at 30 June, annual; the US series is the "
        "daily total public debt.",
    ),
    "ABS_GFS_NET_DEBT_GDP": (
        False,
        "Commonwealth net debt (L2) as a percentage of GDP as at 30 June, annual; the US series "
        "is quarterly federal debt.",
    ),
    "ABS_REAL_UNIT_LABOUR_COSTS": (
        True,
        "Real (price-adjusted) unit labour costs, trend estimate. Nominal unit labour cost is "
        "not published by the ABS.",
    ),
    "RBA_BILL_3M": (False, "Bank bills, not Treasury notes (the RBA stopped those in 2013)."),
    "RBA_BUSINESS_CREDIT": (False, "Credit to non-financial business, not C&I loans."),
    "RBA_PERSONAL_CREDIT": (False, "Other personal credit (cards, personal loans)."),
    "RBA_GOVERNMENT_SECURITIES": (False, "Long-term securities only; BIS has short and long."),
    "RBA_CORPORATE_SECURITIES": (False, "Long-term securities only; BIS has short and long."),
    "RBA_FINANCIAL_SECURITIES": (False, "Long-term securities only; BIS has short and long."),
}
MATCHES.update({k: (_weak(n) if w else _close(n)) for k, (w, n) in _AU_NOTES.items()})
PROXY_FOR["ABS_REAL_UNIT_LABOUR_COSTS"] = ("AU", "unit_labour_costs")
PROXY_FOR["ABS_MANUFACTURING_OUTPUT"] = ("AU", "industrial_production")
PROXY_FOR["ABS_MINING_OUTPUT"] = ("AU", "industrial_production")
PROXY_FOR["ABS_COMPENSATION_OF_EMPLOYEES"] = ("AU", "personal_income")


# Why a series' history is shorter than the indicator's, or has a hole, where that was checked at
# the publisher (shown in the admin dashboard beside the indicator).
HISTORY_NOTES: dict[str, str] = {
    "ABS_GFS_NET_LENDING": (
        "Starts in 1998-99: the first year of the ABS's accrual-basis tables (the oldest release "
        "with them, 2006-07, begins there)."
    ),
    "ABS_GFS_INTEREST_EXPENSE": (
        "Starts in 1998-99: the first year of the ABS's accrual-basis tables. The row was renamed "
        "in the 2017-18 release; the old and new rows agree in all nine overlapping years."
    ),
    "ABS_GFS_GROSS_DEBT": (
        "Starts in 1998-99 (first accrual year) and has no value for 2017-18 to 2019-20. From the "
        "2017-18 release the ABS publishes debt securities and loans as separate lines (no "
        "combined borrowing line) and added the combined debt matrices only in the 2020-21 "
        "release; adding the two lines would be a derived series (rule 16). Borrowing (to "
        "2016-17) and the matrix (from 2020-21) cover the same instruments; no year overlaps, "
        "so that is an assumption."
    ),
    "ABS_GFS_NET_DEBT_GDP": (
        "Starts in 2020-21: the ABS first published net debt as a percentage of GDP (debt "
        "matrices) in the 2020-21 release. It is not in the 2018-19 release (all 93 files "
        "read) nor in the Commonwealth tables of the other releases since 2007-08; dividing "
        "dollar net debt by GDP would be a derived series (rule 16)."
    ),
}


def match_of(series_id: str) -> Match:
    """The match of a series; DIRECT when no decision says otherwise."""
    return MATCHES.get(series_id, DIRECT_MATCH)


def usable_across_countries(qualities: list[MatchQuality], allow_close: bool = False) -> bool:
    """Whether series of these qualities may be drawn or scored against each other.

    Only DIRECT by default; CLOSE_PROXY when the user opts in; WEAK_PROXY never.
    """
    allowed = {"DIRECT", "CLOSE_PROXY"} if allow_close else {"DIRECT"}
    return all(q in allowed for q in qualities)
