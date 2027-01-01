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

from app.data.gap_ids import HICP_GEO, LABOUR_COST_ECONOMIES, WHOLE_LABOUR_COST_ECONOMIES
from app.data.imf_outlook_ids import OUTLOOK_DIFFERS, OUTLOOK_HISTORY
from app.data.public_finance_notes import DIFFERS, HISTORY
from app.data.stand_ins import STAND_INS
from app.data.wto_ids import ESTIMATED, WTO_SERIES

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
    "STATCAN_COMMERCIAL_CONSTRUCTION_PRICES": ("CA", "commercial_property_prices"),
    "STATCAN_RAW_MATERIALS_PRICES": ("CA", "producer_prices"),
    "STATCAN_PRIMARY_INCOME": ("CA", "real_income_excl_transfers"),
    "STATCAN_EI_CLAIMS": ("CA", "initial_jobless_claims"),
    "ESTAT_EA_ESI": ("EA", "leading_index"),
    "ESTAT_EA_HH_INCOME": ("EA", "personal_income"),
    "ESTAT_EA_OPERATING_SURPLUS": ("EA", "corporate_profits"),
    "ESTAT_EA_LTU_RATE": ("EA", "unemployment_duration"),
}

# Indicator -> the narrower one that fills its cell where a country has no series of its own
# (owner's decision, 27 Dec 2026). The series keeps its own name and indicator and is stored once
# (rule 16): only the coverage cell counts it, as a close match. A country's own series comes first.
STANDS_IN: dict[str, str] = {"producer_prices": "industrial_producer_prices"}
STAND_IN_NOTE = (
    "Close match: national Industrial Producer Price Index used where a broader PPI/Final Demand "
    "series is unavailable."
)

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
    "STATCAN_NEW_HOME_SALES": _close(
        "Counted when sold and finished, in metropolitan areas; the US counts signed contracts."
    ),
    "STATCAN_COMMERCIAL_CONSTRUCTION_PRICES": _weak(
        "Construction costs of commercial buildings, not property values; proxy for "
        "commercial_property_prices."
    ),
    "STATCAN_RAW_MATERIALS_PRICES": _weak(
        "Input prices paid by producers, not the prices they receive; proxy for producer_prices."
    ),
    "STATCAN_EI_CLAIMS": _weak(
        "Monthly, and counts renewals as well as first claims; the jump of January 2007 is "
        "unexplained; proxy for initial_jobless_claims."
    ),
    "STATCAN_PRIMARY_INCOME": _weak(
        "Income before government transfers, not adjusted for inflation and quarterly; proxy for "
        "real_income_excl_transfers."
    ),
    # United States and euro area series merged under one concept on 16 Dec 2026
    "ESTAT_EA_HHCONS": _close("Quarterly, in euro; the US series is monthly real PCE."),
    "ESTAT_EA_SERV": _close("HICP services; the US series is CPI services."),
    "ESTAT_PERMITS_NO": _close("An index of dwellings permitted; the US series counts them."),
    "ESTAT_PERMITS_SE": _close("An index of dwellings permitted; the US series counts them."),
    "ESTAT_PERMITS_DK": _close("An index of dwellings permitted; the US series counts them."),
    "ESTAT_VACANCY_NO": _close("A vacancy rate, not the number of openings."),
    "ESTAT_VACANCY_SE": _close("A vacancy rate, not the number of openings."),
    "ESTAT_VACANCY_DK": _close(
        "A vacancy rate, not the number of openings; business activities only, not public ones."
    ),
    "CSD_VACANCIES": _close("Quarterly, and the civil service is left out."),
    "HKMA_EFN_2Y": _close(
        "Exchange Fund Notes, issued by the monetary authority, not the government."
    ),
    "BCB_29034": _close(
        "Debt service of households to the financial system, to disposable income."
    ),
    "ESTAT_EA_LCI": _close(
        "Labour cost per hour in industry, construction and market services; public services are "
        "left out, and the US index holds the job mix fixed."
    ),
    "RESC.Q.I9._T.N._TC.TVAL.4F0.TH.N.IX": _close(
        "Commercial property of all kinds, quarterly, and published late."
    ),
    "ESTAT_EA_ESI": _weak("A mix of surveys, not an index built to lead; proxy for leading_index."),
    "ESTAT_EA_HH_INCOME": _weak(
        "Disposable income, after tax, quarterly; proxy for personal_income."
    ),
    "ESTAT_EA_OPERATING_SURPLUS": _weak(
        "Surplus before interest, tax and wear, not profit; proxy for corporate_profits."
    ),
    "ESTAT_EA_LTU_RATE": _weak(
        "Share out of work a year or more, not average weeks; proxy for unemployment_duration."
    ),
    "ESTAT_EA_VACANCY_RATE": _close("A vacancy rate, not the number of openings."),
    "ESTAT_EA_BUILDING_PERMITS": _close(
        "An index of dwellings permitted, not a count; residential buildings only."
    ),
    "ESTAT_EA_ULC": _close("Whole economy; the US series is manufacturing."),
    "ESTAT_EA_WHOLESALE": _close("Turnover index, not an amount of money."),
    "ESTAT_EA_RETAIL_VALUE": _close(
        "Retail turnover index without restaurants and cafes; the US series includes them."
    ),
    "BSI.M.U2.Y.U.A20.A.1.U2.2240.Z01.E": _close(
        "All bank loans to companies, not only commercial and industrial loans."
    ),
    "BSI.M.U2.Y.U.A21.A.1.U2.2250.Z01.E": _close(
        "Consumer loans from banks only; the US total includes other lenders."
    ),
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
    "ESTAT_PERMITS_NO": (
        "Starts January 2000 in this unit. Monthly figures of a small economy jump with large "
        "projects and policy deadlines. OPEN: national series before then were not read."
    ),
    "ESTAT_PERMITS_SE": (
        "Starts January 2000 in this unit. Monthly figures of a small economy jump with large "
        "projects and policy deadlines. OPEN: national series before then were not read."
    ),
    "ESTAT_PERMITS_DK": (
        "Starts January 1998 in this unit. Monthly figures of a small economy jump with large "
        "projects and policy deadlines. OPEN: national series before then were not read."
    ),
    "ESTAT_VACANCY_NO": (
        "Starts January 2010 on NACE Rev. 2.1. OPEN: the earlier classification and national "
        "series were not joined."
    ),
    "ESTAT_VACANCY_SE": (
        "Starts January 2010 on NACE Rev. 2.1. OPEN: the earlier classification and national "
        "series were not joined."
    ),
    "ESTAT_VACANCY_DK": (
        "Starts January 2010 on NACE Rev. 2.1. OPEN: the earlier classification and national "
        "series were not joined."
    ),
    "ONS_AP2Y": (
        "Starts May 2001, when the ONS Vacancy Survey begins. OPEN: earlier jobcentre"
        " figures were not read."
    ),
    "CSD_VACANCIES": ("Starts March 2000. OPEN: earlier C&SD releases were not read."),
    "HKMA_EFN_2Y": (
        "Starts November 1991 in the table. OPEN: earlier HKMA publications were not read."
    ),
    "BCB_29034": (
        "Starts March 2005, the first month the central bank serves. OPEN: earlier"
        " sources were not read."
    ),
    "ESTAT_EA_LCI": (
        "Starts January 2002 for industry, construction and market services (NACE B to N). The "
        "series with public services starts in 2010 and is not used."
    ),
    "RESC.Q.I9._T.N._TC.TVAL.4F0.TH.N.IX": (
        "Starts January 2000. OPEN: national sources with earlier data were not read; the ECB's "
        "older series ends in June 2018 and is not joined."
    ),
    "ESTAT_EA_HH_INCOME": (
        "Starts January 1999 for the euro area of 21. OPEN: national accounts before 1999 were "
        "not read or joined."
    ),
    "ESTAT_EA_OPERATING_SURPLUS": (
        "Starts January 1999 for the euro area of 21. OPEN: national accounts before 1999 were "
        "not read or joined."
    ),
    "ESTAT_EA_LTU_RATE": (
        "Starts January 2009 for the euro area of 21. OPEN: annual and national figures before "
        "2009 were not read or joined."
    ),
    "ESTAT_EA_VACANCY_RATE": (
        "Starts 2006 in the current activity classification (NACE Rev. 2.1). OPEN: the closed "
        "Rev. 2 table ends in 2025 and is not joined."
    ),
    "ESTAT_EA_BUILDING_PERMITS": (
        "Starts January 2005 for the euro area. The December 2005 jump is Greece, ahead of "
        "VAT on new buildings (an inference from timing). OPEN: quarterly permits from 1992 "
        "were not read for the euro area."
    ),
    "ESTAT_EA_ULC": (
        "Starts 1995 with the European national accounts. OPEN: older national figures were "
        "not joined."
    ),
    "ESTAT_EA_WHOLESALE": ("Starts January 2000. OPEN: no older euro-area turnover was read."),
    "ESTAT_EA_RETAIL_VALUE": ("Starts January 2000. OPEN: no older euro-area turnover was read."),
    "BSI.M.U2.Y.U.A20.A.1.U2.2240.Z01.E": (
        "Starts January 2003, where the seasonally adjusted series starts; unadjusted stocks "
        "run from September 1997 and are not joined (rule 29). The ECB reclassifies loans at "
        "times, and the euro area gains members."
    ),
    "BSI.M.U2.Y.U.A21.A.1.U2.2250.Z01.E": (
        "Starts January 2003, where the seasonally adjusted series starts; unadjusted stocks "
        "run from September 1997 and are not joined (rule 29). Large moves are ECB "
        "reclassifications, and the euro area gains members."
    ),
    # Checked at the producer on 19 Dec 2026 (rule 40); sources in docs/assumptions-register.md.
    "STATCAN_RETAIL_SALES": (
        "From 1991 by joining archived table 20-10-0008-01 to the current 20-10-0067-01 at January "
        "2017. The current table is 3.7 to 6.7% higher where both exist (2017 to 2022) and moves "
        "the same way (yearly changes within 0.6 points), so only the change in 2017-01 is a break."
    ),
    "STATCAN_BUILDING_PERMITS": (
        "From 1990 by joining archived tables 34-10-0008-01 (to 2016) and 34-10-0285-01 (2017) to "
        "the current 34-10-0292-01. Levels are equal or within 3.5% at the 2018 join (yearly "
        "changes within 0.4 points) and within 8.4% at the 2017 join, so those two months' changes "
        "are breaks."
    ),
    "STATCAN_FACTORY_ORDERS": (
        "From 1990 by joining archived table 16-10-0077-01 (SIC-80 basis) to the current table at "
        "January 1992. Levels differ by up to 6.3% where both exist (1992 to 1997) and yearly "
        "changes by 1.4 points on average, so the change in 1992-01 is a break."
    ),
    "STATCAN_WHOLESALE_SALES": (
        "From 1990 by joining archived table 20-10-0044-01 (SIC-80 basis) to the current table at "
        "January 1993. Levels differ by up to 6.2% where both exist (1993 to 2004) and yearly "
        "changes by 0.9 points on average, so the change in 1993-01 is a break."
    ),
    "BOC_YIELD_10Y": (
        "From 1990 by joining the Bank of Canada's own daily series in Statistics Canada table "
        "10-10-0139-01 to the Valet series (equal over 2001 to 2012, no mismatch)."
    ),
    "BOC_YIELD_2Y": (
        "From 1991-10 (the Bank's own daily 2-year series, Statistics Canada table 10-10-0139-01, "
        "joined to the Valet series, equal over 2001 to 2012); the Bank has no daily 2-year yield "
        "before October 1991."
    ),
    "BOC_TBILL_3M": (
        "From 1990 by joining the Bank of Canada's own daily series in Statistics Canada table "
        "10-10-0139-01 to the Valet series (equal over 2001 to 2012, no mismatch)."
    ),
    "STATCAN_UNEMP_DURATION": (
        "Starts 1997: table 14-10-0342-01 states duration was top-coded at 99 weeks before the "
        "1997 Labour Force Survey redesign and gives no data before it."
    ),
    "STATCAN_EI_CLAIMS": (
        "WARNING: the fall of 23% in December 2006 and the rise of 38% in January 2007 are not "
        "explained at the source; loaded as the owner's exception. No values for March to "
        "September 2020, when the programme's statistics were suspended; October 2020 is about "
        "seven times February. July 2016 holds about 87,000 one-time automatic renewals. OPEN: "
        "the adjusted series starts January 1997; unadjusted claims go back to 1943."
    ),
    "STATCAN_RETAIL_VOLUME": (
        "Starts January 1992, the first month of the oldest seasonally adjusted table in 1997 "
        "dollars. The same table has unadjusted figures from 1986, which are not joined."
    ),
    "STATCAN_TRADE_BALANCE": (
        "Goods only, although other economies count services here too. The current table starts "
        "in January 1997; 1990 to 1996 come from Statistics Canada's archived table "
        "12-10-0070-01."
    ),
    "STATCAN_JOB_VACANCIES": (
        "Starts 2015-04: the Job Vacancy and Wage Survey began in 2015; the older Job Vacancy "
        "Statistics tables (from 2011-03) are unadjusted three-month averages, a different measure."
    ),
    "ABS_WAGE_PRICE_INDEX": (
        "Starts 1997 Q3: the ABS first compiled the Wage Price Index for the September 1997 "
        "quarter; the earlier Award Rates of Pay Index is a different measure."
    ),
    "ABS_PRODUCER_PRICES": (
        "Starts 1998 Q3: the ABS stage-of-production framework begins in September 1998."
    ),
    "BOPGSTB": "Starts 1992: Census states monthly trade data run from 1992 (annual from 1960).",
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
        "so that is an assumption. For the missing years see the debt securities series "
        "(ABS_GFS_DEBT_SECURITIES)."
    ),
    "ABS_GFS_DEBT_SECURITIES": (
        "Starts June 2009 (2008-09), the first year of this line: the 2017-18 release introduced "
        "it and went back ten years. Before then only the combined borrowing line exists."
    ),
    "ABS_GFS_NET_DEBT_GDP": (
        "Starts in 2020-21: the ABS first published net debt as a percentage of GDP (debt "
        "matrices) in the 2020-21 release. It is not in the 2018-19 release (all 93 files "
        "read) nor in the Commonwealth tables of the other releases since 2007-08; dividing "
        "dollar net debt by GDP would be a derived series (rule 16)."
    ),
}


_NAICS = "Starts 1992: Census's NAICS-based series begins in 1992; the earlier data are on the SIC "
_NAICS += "classification, a different definition (rule 16)."
_BOP_JP = (
    "Starts 1996 Q1 in the OECD's table. Checked 25 Dec 2026: the Bank of Japan's discontinued "
    "monthly table (to December 2001) starts in January 1985, but in yen; this is seasonally "
    "adjusted US dollars, so a join would need a conversion that nobody publishes."
)
_BOP_CN = "Starts 1998 Q1: China's SAFE compiles quarterly balance of payments only from 1998."
_HICP = (
    "Starts 1997-01: the ECB index begins in January 1996, so the annual rate begins a year later."
)
_BPKEYS = ("GCRE", "GDEB", "IN1BAL", "IN2BAL", "KABAL", "SBAL", "SCRE", "SDEB")
HISTORY_NOTES.update(
    {
        "FSO_RETAIL_SALES": (
            "Starts 2000: the Federal Statistical Office's turnover survey states its monthly "
            "series run from 2000; no older series of the same measure was found."
        ),
        "FSO_WHOLESALE_SALES": (
            "Starts 2021: the wholesale trade breakdown of the Federal Statistical Office's "
            "turnover survey begins in January 2021; the Office publishes no older monthly "
            "wholesale series."
        ),
        "CSD_CORE_CPI": (
            "Starts January 2007: checked 23 Dec 2026, table 510-60002 (underlying consumer "
            "price index) holds 239 months from January 2007. Its notes say it nets out the "
            "government's one-off relief measures, which began in 2007. The composite index "
            "(table 510-60001) goes back further but is a different measure and is not spliced "
            "in (rule 16)."
        ),
        "CSD_RETAIL_VOLUME": (
            "Starts October 2004: checked 23 Dec 2026, table 620-67001 holds 265 months from "
            "October 2004. Its notes say past statistics on the previous industrial "
            "classification (HSIC 1.1) can be downloaded; that file was not found on 23 Dec 2026 "
            "(the Department's download links load by script) and is a different classification, "
            "so it would not be spliced in (rules 16 and 42). Open: locate it."
        ),
        "CSD_RETAIL_VALUE": (
            "Starts October 2004: checked 23 Dec 2026, table 620-67001 holds 265 months from "
            "October 2004. Its notes say past statistics on the previous industrial "
            "classification (HSIC 1.1) can be downloaded; that file was not found on 23 Dec 2026 "
            "(the Department's download links load by script) and is a different classification, "
            "so it would not be spliced in (rules 16 and 42). Open: locate it."
        ),
        "HKMA_HIBOR_3M": (
            "Starts July 1996: checked 23 Dec 2026, the Monetary Authority's end-of-period, "
            "period-average and daily interbank rate tables all begin in July 1996 (daily: "
            "1 July 1996), 365 months, none empty. HIBOR before then was compiled by the Hong "
            "Kong Association of Banks, a different producer: not read, and not spliced in "
            "(rules 16 and 33)."
        ),
        "CSD_UNEMPLOYMENT_RATE": (
            "Holes from January 1990 to February 1993: checked 23 Dec 2026, table 210-06101 holds "
            "a value only for the 3-month windows ending March, June, September and December "
            "before 1993 (the first value from 1990 is March 1990, then 24 empty months inside "
            "the series; it is monthly from March 1993). "
            "The table's notes give no reason. Not filled (rule 40.4)."
        ),
        "CSD_EMPLOYMENT": (
            "Holes from January 1990 to February 1993: checked 23 Dec 2026, table 210-06101 holds "
            "a value only for the 3-month windows ending March, June, September and December "
            "before 1993 (the first value from 1990 is March 1990, then 24 empty months inside "
            "the series; it is monthly from March 1993). "
            "The table's notes give no reason. Not filled (rule 40.4)."
        ),
        "SNB_BILL_3M": (
            "Starts 1992: the Swiss National Bank holds no monthly value for Confederation "
            "money market debt register claims (3-month) before January 1992 (earlier months "
            "are empty in the published table)."
        ),
        "FSO_JOB_VACANCIES": (
            "Starts 1997: the Office holds no published count before the first quarter of 1997 "
            "(earlier quarters are marked as existing but not disseminated)."
        ),
    }
)
_VIP = (
    "Starts 1993: the API holds 2002 on and was joined to Census's own seasonally adjusted history "
    "workbooks, equal over the 298 months both hold; the history page offers none before "
    "January 1993."
)
HISTORY_NOTES.update(
    {f"CENSUS_VIP_{k}": _VIP for k in ("V_AXXXX", "P_AXXXX", "T_A00XX", "T_ANRXX")}
)
HISTORY_NOTES.update(
    {
        sid: _NAICS
        for sid in (
            "CENSUS_M3_NO_MTM",
            "CENSUS_M3_TI_MTM",
            "CENSUS_M3_UO_MTM",
            "CENSUS_M3_VS_MTM",
            "CENSUS_ADVM3_NO_DXT",
            "CENSUS_ADVM3_NO_MDM",
            "CENSUS_MARTS_SM_441",
            "CENSUS_MARTS_SM_44X72",
            "CENSUS_MARTS_SM_44Y72",
            "CENSUS_MWTS_SM_42",
            "CENSUS_MWTS_IM_42",
        )
    }
)
HISTORY_NOTES.update({f"OECD_BOP_{k}_JPN": _BOP_JP for k in _BPKEYS} | {"OECD_CA_JPN": _BOP_JP})
HISTORY_NOTES.update({f"OECD_BOP_{k}_CHN": _BOP_CN for k in _BPKEYS} | {"OECD_CA_CHN": _BOP_CN})
HISTORY_NOTES.update({
    "HICP.M.U2.N.000000.4D0.ANR": _HICP, "HICP.M.U2.N.XEF000.4D0.ANR": _HICP,
    "BOPGSTB": (
        "Starts 1992: the Census Bureau states monthly trade data run from 1992 "
        "(annual from 1960)."
    ),
    "TREAS_DEBT_TOTAL": (
        "Starts 1993-04, the Fiscal Data API's first record; the older Historical "
        "Debt Outstanding table is annual, a different frequency."
    ),
    "NEWORDER": _NAICS,
    "ISRATIO": _NAICS,
    "PCEC96": (
        "OPEN: FRED shows chained-dollar monthly spending only from 2007-01 and has blanked the "
        "older months it once held; the producer's reason has not been read."
    ),
    "CLVMNACSCAB1GQIT": (
        "OPEN: FRED shows Italy's GDP from 1996 Q1 and has blanked 1995; the producer's reason has "
        "not been read."
    ),
    "PPIFIS": (
        "Starts 2009-11: BLS final-demand producer price indexes carry history only "
        "from November 2009."
    ),
    "ECIALLCIV": (
        "Starts 2001 Q1: BLS's NAICS-based index begins in March 2001; the "
        "SIC-based series (1975) was frozen in March 2022."
    ),
    "FM.D.U2.EUR.4F.KR.DFR.LEV": (
        "Starts 1999-01-01, the euro launch: there is no euro-area deposit facility "
        "rate before it."
    ),
    "MOF_BOP_TRADE_SA": (
        "The Ministry's table starts in 1996-01. 1990 to 1995 are the Bank of Japan's discontinued "
        "table on the previous manual: same measure and unit, single months differ (break "
        "registered at 1996-01)."
    ),
    "ESTAT_RETAIL_SE": (
        "Starts 1991-01, Sweden's first month. To 2022-12 the index is on 2015 = 100, from 2023-01 "
        "on 2021 = 100: the step of about 13% in January 2023 is a change of base, not a fall in "
        "sales, and no change is calculated across it."
    ),
    **{
        f"MOF_IIP_{k}": (
            "Starts 2014 Q1, the first quarter on the current manual. 2014 is from the Bank of "
            "Japan, equal to the Ministry in all 47 shared quarters; before it only annual "
            "positions exist (from 1996)."
        )
        for k in ("NET", "ASSETS", "LIAB")
    },
    "WALCL": (
        "Starts 1996-06-26: the first weekly H.4.1 release in the Federal Reserve's archive. Weeks "
        "before 2002-12-18 are as first published; a 2013 change of presentation lowers later ones "
        "by 0.13%."
    ),
    "ONS_J5EK": (
        "Starts 1996-01: the ONS dataset is empty for all retailing including fuel "
        "before it; the ex-fuel series (1988) is a different measure."
    ),
})  # fmt: skip


# Owner declarations: a history that is held but whose treatment is still to be decided. Shown
# beside the indicator in the admin dashboard until the owner settles it (rules 16, 36, 40, 42).
# None is open: the seven Canadian joins were settled on 24 Dec 2026 (kept; the numbers are in
# HISTORY_NOTES and docs/assumptions-register.md).
OPEN_DECISIONS: dict[str, str] = {}


MATCHES.update(
    {
        "SINGSTAT_CORE_CPI": _close(
            "Excludes accommodation and private transport, not food and energy."
        ),
        "SINGSTAT_SERVICES_CPI": _close(
            "MAS's services measure, a part of its core measure; it leaves out accommodation."
        ),
        "SINGSTAT_PRODUCER_PRICES": _close("Goods made in Singapore, exports included."),
        "SINGSTAT_INDUSTRIAL_PRODUCTION": _close("Manufacturing only; no mines or utilities."),
        "SINGSTAT_RETAIL_SALES": _close("An index of retail trade; food services are separate."),
        "SINGSTAT_JOB_VACANCIES": _close(
            "Before 2006 private establishments with at least 25 employees only; the US series "
            "covers all sizes."
        ),
        "SINGSTAT_UNIT_LABOUR_COST": _close("Whole economy; the US series is manufacturing only."),
        "SINGSTAT_BUSINESS_EXPECTATIONS": _close(
            "Net balance of manufacturers' 6-month outlook; the shared series is an index "
            "around 100."
        ),
        "SINGSTAT_BUSINESS_LOANS": _close("All bank loans to resident businesses, not C&I."),
        "SINGSTAT_OFFICE_PRICES": _close("Offices in the Central Region only."),
        "SINGSTAT_BUDGET_BALANCE": _close(
            "Cash basis, and it includes land sales and capital receipts."
        ),
    }
)
HISTORY_NOTES.update(
    {
        "SINGSTAT_M3": (
            "Starts January 1991: checked 24 Dec 2026, the Monetary Authority's historical table "
            "(M920281) begins in January 1991 and the current one (M701111) in July 2021. Older "
            "figures on the Authority's own site were not read. Open: read them."
        ),
        "SINGSTAT_BUSINESS_LOANS": (
            "Starts July 2021: checked 24 Dec 2026, the tables' note says the data were revised "
            "from July 2021 after changes to MAS Notices 610 and 1003, and that the previous "
            "series was discontinued and is on the Authority's own site. That file was not read. "
            "Open: read it."
        ),
        "SINGSTAT_YIELD_10Y": (
            "Starts June 1998: checked 24 Dec 2026, table M700071 holds the 2-year and 5-year "
            "yields from January 1988 and the 10-year yield from June 1998. The table gives no "
            "reason; the Authority's own site was not read. Open: confirm when the 10-year bond "
            "was first quoted."
        ),
        "SINGSTAT_BUDGET_BALANCE": (
            "Starts April 2011: checked 24 Dec 2026, the monthly table (M130621) begins then; the "
            "annual tables (M130611, M130601) begin in 2005 and are a lower frequency, so they "
            "are not joined (rule 16)."
        ),
        "SINGSTAT_SERVICES_CPI": (
            "Starts January 2014: checked 24 Dec 2026, table M213891 holds the services measure "
            "from January 2014 and MAS core inflation from January 1990; the annual table "
            "(M213901) holds the same measures. No older services measure was found."
        ),
        **dict.fromkeys(
            ("SINGSTAT_NIIP", "SINGSTAT_EXTERNAL_ASSETS", "SINGSTAT_EXTERNAL_LIABILITIES"),
            "Starts 2013 Q4: checked 24 Dec 2026, the quarterly table (M060241) begins then; the "
            "annual table (M060231) goes back to 2001 and is a lower frequency, so it is not "
            "joined (rule 16).",
        ),
    }
)

_IN_IIP = (
    "Starts 2006 Q1: checked 24 Dec 2026, the IMF's quarterly India data begin then; its annual "
    "figures begin in 1996 and are a lower frequency, so they are not joined (rule 16). The "
    "Reserve Bank's own tables could not be read. Open: read them."
)
_IN_QNA = (
    "Starts 1996 Q2: checked 24 Dec 2026, the statistics ministry's metadata says quarterly "
    "accounts run from 1996-97; the OECD holds nothing older and the World Bank only annual data."
)
HISTORY_NOTES.update(
    {
        "OECD_GDP_IND": _IN_QNA,
        "OECD_HHCONS_IND": _IN_QNA,
        "OECD_IP_IND": (
            "Starts April 1994: checked 24 Dec 2026, the OECD and FRED hold nothing older. An "
            "older national index (base 1980-81) exists, but the ministry's site did not answer. "
            "Open: read it."
        ),
        "OECD_IRLT_IND": (
            "Starts December 2011: checked 24 Dec 2026, the OECD holds nothing older. The IMF's "
            "old government bond yield (FRED INTGSBINM193N) runs January 2005 to May 2017 but "
            "states no maturity and differs by up to 0.45 points, so it is not joined. Open: "
            "read the Reserve Bank's own yields."
        ),
        "OECD_IR3_IND": (
            "Starts November 2011: checked 24 Dec 2026, the OECD and FRED hold nothing older. "
            "Open: read the Reserve Bank's own bill yields."
        ),
        "OECD_LEADING_IND": (
            "Starts April 1994: checked 24 Dec 2026, the indicator is built from production "
            "series that the OECD holds from that month."
        ),
        **dict.fromkeys(
            ("IMF_IIP_NET_IND", "IMF_IIP_ASSETS_IND", "IMF_IIP_LIABILITIES_IND"), _IN_IIP
        ),
    }
)

MATCHES.update(
    {
        "OECD_IR3_IND": _close(
            "The OECD's 3-month market rate; not confirmed to be a treasury bill yield."
        ),
        "OECD_M3_IND": _close("Broad money M3; the US series is M2."),
    }
)


def match_of(series_id: str) -> Match:
    """The match of a series; DIRECT when no decision says otherwise."""
    return MATCHES.get(series_id, DIRECT_MATCH)


def stand_in_match(series_id: str) -> Match:
    """The match of a series counted for a wider indicator, with its own difference if any."""
    return _close(f"{STAND_IN_NOTE} {match_of(series_id).note}".strip())


def usable_across_countries(qualities: list[MatchQuality], allow_close: bool = False) -> bool:
    """Whether series of these qualities may be drawn or scored against each other.

    Only DIRECT by default; CLOSE_PROXY when the user opts in; WEAK_PROXY never.
    """
    allowed = {"DIRECT", "CLOSE_PROXY"} if allow_close else {"DIRECT"}
    return all(q in allowed for q in qualities)


# New Zealand, checked 24 Dec 2026 (docs/intake-records.csv holds each place searched).
_NZ_IIP = (
    "Starts 2000 Q2: checked 24 Dec 2026, the IMF's annual figures begin in 2000 too, and Stats "
    "NZ's own ratio of the position to GDP starts in the same quarter. Open: find the reason."
)
HISTORY_NOTES.update(
    {
        "STATSNZ_LABOUR_COST": (
            "Starts December 1992, the index's first quarter; hourly earnings run from 1989 but "
            "are a different measure."
        ),
        "STATSNZ_MANUFACTURING_PRICES": (
            "Starts June 1994: the OECD's copy goes back to 1960 but falls 6.3% where Stats NZ's "
            "series begins, so it is another series and is not joined. Open: find the reason."
        ),
        "STATSNZ_RETAIL_VOLUME": (
            "Starts September 1995: an OECD series runs from 1963, but its quarterly growth "
            "differs by 1.9 points on average, so it is not joined. Open: find the reason."
        ),
        "STATSNZ_RETAIL_SALES": (
            "From June 1990 by joining the OECD's copy of the same figures (FRED SLRTTO02NZQ189S) "
            "to Stats NZ's file at September 1995; the two are equal to June 2017, after which "
            "Stats NZ revised its own. Nothing older was found."
        ),
        "STATSNZ_WHOLESALE_SALES": (
            "Starts March 1995: Stats NZ's file and FRED hold nothing older. Open: find the reason."
        ),
        "IMF_BROAD_MONEY_NZL": (
            "From 1990 by joining the OECD's copy (FRED MABMM301NZM189N) to the IMF's series at "
            "January 2013; the two are equal in all 131 shared months."
        ),
        **dict.fromkeys(
            ("IMF_IIP_NET_NZL", "IMF_IIP_ASSETS_NZL", "IMF_IIP_LIABILITIES_NZL"), _NZ_IIP
        ),
    }
)
_BIS_NOMINAL = "Nominal value; the US series is at market value. Read from FRED's copy of the BIS."
MATCHES.update(
    {
        "STATSNZ_MANUFACTURING_OUTPUT": _close(
            "Manufacturing part of GDP, quarterly; the US series adds mining and utilities."
        ),
        "STATSNZ_LABOUR_COST": _close(
            "Salary and wage rates only; the US index also counts benefits."
        ),
        "STATSNZ_RETAIL_VOLUME": _close("Includes cars, fuel, accommodation and food services."),
        "STATSNZ_CAR_REGISTRATIONS": _close(
            "Number of cars first registered, used imports included; the US series is dealer sales."
        ),
        "STATSNZ_DWELLING_CONSENTS": _close("Monthly number, not seasonally adjusted."),
        "HKMA_HIBOR_3M": _close("Interbank rate; the US series is a Treasury bill."),
        "IR3TIB01NZM156N": _close("90-day bank bill rate; the US series is a Treasury bill."),
        "IMF_BROAD_MONEY_NZL": _close("The Reserve Bank's broad money; the US series is M2."),
        "ULQEUL01NZQ659S": _close("Whole economy, yearly growth; the US series is manufacturing."),
        "QNZGAN770A": _close(_BIS_NOMINAL),
        "QINGAN770A": _close(_BIS_NOMINAL),
    }
)
HISTORY_NOTES["BIS_DSSCG_IN"] = (
    "Starts 2011 Q1: checked 24 Dec 2026, the BIS holds India's long-term government securities "
    "only from that quarter. Its older copy on FRED counts short-term bills alone before 2011, "
    "and its annual figures from 1995 are a lower frequency, so neither is joined."
)
MATCHES.update(
    {
        "BIS_DSSCG_IN": _close("Central government only, at face value; states are left out."),
        "BIS_DSSCG_NZ": _close("Central government only, securities issued in New Zealand."),
    }
)

# Holes inside a series (rule 40.4): the publisher's own file has no value there. Read 25 Dec 2026.
_BLS_OCT_2025 = "No value for October 2025: the Bureau of Labor Statistics did not publish it."
HISTORY_NOTES.update(
    dict.fromkeys(
        ("CE16OV", "CPIAUCSL", "CPILFESL", "CUSR0000SAS", "UEMPMEAN", "UNRATE"), _BLS_OCT_2025
    )
    | {
        "ABS_REAL_UNIT_LABOUR_COSTS": (
            "No values from 2019 Q2 to 2023 Q2: the ABS lists the 17 quarters of this trend "
            "series without a figure."
        ),
        "ABS_JOB_VACANCIES": (
            "No values from 2008 Q3 to 2009 Q3: the ABS file has none for those five quarters."
        ),
        "ABS_TRIMMED_MEAN": "Quarterly to early 2025, then monthly: a change by the ABS itself.",
        "ABS_SERVICES_CPI": "Quarterly to September 2018, then monthly: the ABS's own change.",
        "BIS_CBPOL_JP": (
            "No values for March 1999 to July 2000, April 2001 to February 2006 and May 2013 to "
            "August 2016: the BIS file has none."
        ),
        "IMF_RES_KWT": (
            "No values from July 1990 to November 1991: the IMF file has none for those months."
        ),
        "IMF_RES_MLT": (
            "No values for October and November 2003: the IMF file has none for those months."
        ),
        "WB_CAB_GRC": (
            "No value for 1998: the World Bank lists the year without a figure (25 Dec 2026)."
        ),
    }
)


def _also(series_id: str, reason: str) -> None:
    """Add a reason to the one already recorded, if any."""
    HISTORY_NOTES[series_id] = (
        f"{HISTORY_NOTES.get(series_id, '')} {reason} Checked 25 Dec 2026.".strip()
    )


_YEAR_ENDS = {"CZ": "1999", "DE": "2003", "HR": "2000", "SE": "1998", "SI": "2000"}
for _geo, _year in _YEAR_ENDS.items():
    for _part in ("IIPA", "IIPL", "IIPN"):
        _also(
            f"ESTAT_BOP_{_part}_{_geo}",
            f"Only the fourth quarter of each year to {_year}: Eurostat has no other quarters.",
        )
for _part in ("IN1BAL", "IN2BAL", "SBAL"):
    _also(
        f"ESTAT_BOPM_{_part}_MT", "No values from February to May 2010: Eurostat's table has none."
    )
for _id, _reason in {
    "ESTAT_BOPM_KABAL_RS": "No values for the twelve months of 2022: Eurostat's table has none.",
    "ESTAT_CCI_LV": "No values from April 2000 to April 2001: Eurostat's table has none.",
    "IMF_RES_ARM": "Only quarter ends in 1993: the IMF file has no other months of that year.",
    "IMF_RES_AZE": "Only quarter ends in 1993 and 1994: the IMF file has no other months.",
    "IMF_RES_BGR": "Only quarter ends in 1992 and 1993: the IMF file has no other months.",
    "IMF_RES_BRN": "Only year ends for 1999 to 2001: the IMF file has no other months.",
    "IMF_RES_LUX": "Gaps between 1990 and 1998, some of them months long: in the IMF file too.",
    "IMF_RES_MDA": "No values for January and February 1992: the IMF file has none.",
    "IMF_RES_UZB": "No values from March 2000 to December 2012: the IMF file has none.",
    "BIS_DSSNFC_EE": "No values for ten quarters from 2005 to 2007: the BIS lists them empty.",
    "LRUNTTTTZAQ156S": "Every second quarter is empty to 2007: FRED lists them without a value.",
    "RAS.XGOLD.USD": "No value for April 2014: the ECB has neither the total nor gold that month.",
    "RRSFS": "No value for October 2025: FRED lists the month without a value.",
    "TREAS_AVG_RATE_MARKETABLE": (
        "No value for December 2004 and July 2005: the Treasury's table has no line for all "
        "marketable debt in those two months."
    ),
}.items():
    _also(_id, _reason)
_also(
    "RBA_GOVERNMENT_SECURITIES",
    "Only one month in three to June 1994: the Reserve Bank's table has no other months.",
)

# Late starts re-read at the publishers on 25 Dec 2026; these replace the reasons above. "Search
# text" means the publisher's site refuses programs, so only a search engine's extract was read.
_CN_BOP = (
    "Starts 1998 Q1: China's SAFE did not compile quarterly figures at the time; it compiled 1998 "
    "to 2009 later and published them in 2012. Before 1998 it has annual figures only."
)
_NZ_IIP_READ = "Starts June 2000: the complete quarterly series begins there (search text)."
_AU_GFS = (
    "Starts 1998-99 with accrual accounts. Cash figures from 1961-62 to 1997-98 exist; the ABS "
    "says they are not comparable, so they are not joined (search text)."
)
_MLIT = (
    "Starts April 2008: the ministry's survey of buyers became nationwide only then; before that "
    "it covered a few prefectures."
)
HISTORY_NOTES.update(
    dict.fromkeys([k for k, v in HISTORY_NOTES.items() if v == _BOP_CN], _CN_BOP)
    | dict.fromkeys(
        ("IMF_IIP_NET_NZL", "IMF_IIP_ASSETS_NZL", "IMF_IIP_LIABILITIES_NZL"), _NZ_IIP_READ
    )
    | dict.fromkeys(
        ("ABS_GFS_NET_LENDING", "ABS_GFS_INTEREST_EXPENSE", "ABS_GFS_GROSS_DEBT"), _AU_GFS
    )
    | dict.fromkeys(("MLIT_RPPI_JP", "MLIT_CPPI_JP"), _MLIT)
    | {
        "CSD_RETAIL_VALUE": (
            "Starts October 2004 in the Department's data table. OPEN: its monthly survey reports "
            "go back to January 1981 as scanned PDFs on an older classification, 0.1 to 0.2% "
            "apart in the four shared months compared. To be read and joined."
        ),
        "CSD_RETAIL_VOLUME": (
            "Starts October 2004 in the Department's data table. OPEN: its monthly survey reports "
            "go back to January 1981 as scanned PDFs, with other base years. To be read and joined."
        ),
        "SINGSTAT_M3": (
            "Starts January 1991: the Monetary Authority's own historical file starts there too."
        ),
        "SINGSTAT_YIELD_10Y": (
            "Starts June 1998: the first 10-year government bond was auctioned in July 1998; the "
            "longest before was 7 years. The one month between is not explained."
        ),
        "SINGSTAT_BUSINESS_LOANS": (
            "Starts July 2021 with a wider coverage. The Monetary Authority has a total from March "
            "2004 to June 2021 for domestic banking units only: 436,758 in June against 491,963 in "
            "July 2021 (12.6% more), with no shared month, so it is not joined."
        ),
        "SINGSTAT_UNE": (
            "Starts 1992 Q1. OPEN: the Ministry of Manpower lists a file of unemployment rates "
            "for 1957 to 1991, but its site refuses programs; a person must open it."
        ),
        "OECD_IP_IND": (
            "Starts April 1994. An index on base 1980-81 ran from April 1981 to March 1998 with "
            "other weights and no seasonal adjustment, so it is not the same measure (search text)."
        ),
        "OECD_IRLT_IND": (
            "Starts December 2011. OPEN: the Reserve Bank of India's Handbook has month-end yields "
            "by maturity from the 1990s; its site refuses programs, so they were not compared."
        ),
        "OECD_IR3_IND": (
            "Starts November 2011. Auctions of 91-day bills began in January 1993; no monthly "
            "table of their yields was found (search text)."
        ),
        "STATSNZ_WHOLESALE_SALES": (
            "Starts March 1995: the survey was redesigned then, with another classification and "
            "unit. An earlier survey ran from 1989; no table of it was found (search text)."
        ),
        "STATSNZ_MANUFACTURING_PRICES": (
            "Starts June 1994: indexes on the 1996 industry classification go back only that far; "
            "older ones use the previous classification (search text)."
        ),
        "STATSNZ_RETAIL_VOLUME": (
            "Starts September 1995: Stats NZ rebuilt the older figures only from 1995 when it "
            "changed the survey (search text)."
        ),
        "ABS_CORPORATE_PROFITS": (
            "Starts March 2001, when small firms were added. Estimates from September 1994 cover "
            "firms with 20 or more staff only, so they are not joined (search text)."
        ),
        "ABS_WAGE_PRICE_INDEX": (
            "Starts September 1997, the first quarter the ABS compiled this index (search text)."
        ),
        "ABS_PRODUCER_PRICES": (
            "Starts September 1998, the first quarter the ABS compiled these indexes (search text)."
        ),
        "RBA_BUSINESS_CREDIT": (
            "Starts April 2003, the longest the Reserve Bank publishes for non-financial "
            "businesses (search text)."
        ),
    }
)

# Ten-year yields from Eurostat: first month held by Eurostat and by the ECB, which produces them.
_LTY_LATE = {
    "BG": "January 2003",
    "CY": "January 2001",
    "CZ": "April 2000",
    "EE": "June 2020",
    "EL": "September 1992",
    "HR": "December 2005",
    "HU": "January 2001",
    "LT": "January 2001",
    "LV": "January 2001",
    "MT": "January 2001",
    "PL": "January 2001",
    "RO": "April 2005",
    "SI": "March 2002",
    "SK": "January 2001",
}
_LTY_OLDER = {
    "HU": " The OECD has 23 earlier months, up to 0.55 points apart, so they are not joined.",
    "SK": " The OECD has 4 earlier months (from September 2000), another producer, not joined.",
}
HISTORY_NOTES.update(
    {
        f"ESTAT_LTY_{geo}": (
            f"Starts {first}: neither Eurostat nor the ECB, the producer, holds an earlier month "
            f"(checked 25 Dec 2026).{_LTY_OLDER.get(geo, '')}"
        )
        for geo, first in _LTY_LATE.items()
    }
)

# Reasons corrected on 25 Dec 2026 after each was read again at the publisher. These replace what
# stands above for the same series.
_VIP_OLDER = (
    " Census also has monthly figures for 1964 to 2002 on the classification it dropped in August "
    "2003: private is 3.9% higher on average and public 2.9% lower, so they are not joined."
)
_VIP_EMPTY = (
    "Starts January 2002: Census's history workbook shows 0 for this line in every month from 1993 "
    "to 2001, which means no figure; those zeros are not stored."
)
_SIC = {
    "CENSUS_M3_NO_MTM": "6.0% higher on average, 14.1% at most",
    "CENSUS_M3_TI_MTM": "2.1% higher on average, 4.2% at most",
    "CENSUS_M3_UO_MTM": "7.1% higher on average, 10.5% at most",
    "CENSUS_M3_VS_MTM": "4.2% higher on average, 9.9% at most",
    "CENSUS_ADVM3_NO_MDM": "5.7% higher on average, 17.4% at most",
}
HISTORY_NOTES.update(
    {
        "CENSUS_VIP_V_AXXXX": _VIP + _VIP_OLDER,
        "CENSUS_VIP_P_AXXXX": _VIP + _VIP_OLDER,
        "CENSUS_VIP_T_A00XX": _VIP_EMPTY,
        "CENSUS_VIP_T_ANRXX": _VIP_EMPTY,
        **{
            series_id: (
                "Starts 1992 on today's industry classification (NAICS). Census also has 1958 to "
                f"March 2001 on the older one (SIC), {gap}; not joined, the owner's decision."
            )
            for series_id, gap in _SIC.items()
        },
        "DEXMXUS": (
            "Starts 8 November 1993: the Federal Reserve's own history table for the Mexican peso "
            "begins that day. Monthly averages before it are another frequency, not joined."
        ),
        "DEXBZUS": (
            "Starts 2 January 1995: the Federal Reserve's own history table marks every earlier "
            "day as no data for the Brazilian real."
        ),
        "IRLTLT01KRM156N": (
            "Starts October 2000: South Korea first issued 10-year Treasury bonds in 2000."
        ),
        "BBK_YIELD_2Y": (
            "Starts 7 August 1997, the Bundesbank's first daily curve. It holds month-end figures "
            "from 1972, another frequency, not joined."
        ),
        "SNB_BILL_3M": (
            "The Swiss National Bank's portal starts January 1992. 1990 and 1991 are from its own "
            "historical workbook, equal in all 184 shared months."
        ),
        "TREAS_DEBT_TOTAL": (
            "Starts April 1993, the first daily figure. Month-end totals for 1990 to 1993 exist in "
            "the Treasury's scanned Monthly Statement of the Public Debt: another frequency, not "
            "joined."
        ),
        **{
            f"MOF_IIP_{k}": (
                "Starts 2014 Q1, the first quarter on the current manual. Quarterly figures from "
                "2003 Q1 exist on the previous manual, but the Ministry says they are not "
                "continuous with these, and they give no totals, so they are not joined."
            )
            for k in ("NET", "ASSETS", "LIAB")
        },
        "WB_TRD_VEN": (
            "1991 to 2011 are missing: the World Bank shows Venezuela's exports and imports both "
            "as 0 in those years, which means no figure; the zeros are not stored."
        ),
        **{
            f"ESTAT_BOP_IIP{side}_LT": (
                "Starts 1997 Q1: Eurostat shows Lithuania's assets, liabilities and net position "
                "all as 0 for 1995 and 1996, which means no figure; the zeros are not stored."
            )
            for side in "ALN"
        },
    }
)

# Employment and household consumption by country (Eurostat), first quarter held.
_ACCOUNTS_START: dict[str, tuple[str, ...]] = {
    "1991 Q1": (
        "EMP_DE",
        "EMP_IS",
        "HHCONS_DE",
    ),
    "1993 Q1": (
        "EMP_SE",
        "HHCONS_SE",
    ),
    "1995 Q1": (
        "EMP_AT",
        "EMP_BE",
        "EMP_BG",
        "EMP_CY",
        "EMP_CZ",
        "EMP_DK",
        "EMP_EE",
        "EMP_EL",
        "EMP_ES",
        "EMP_HR",
        "EMP_HU",
        "EMP_IE",
        "EMP_IT",
        "EMP_LT",
        "EMP_LU",
        "EMP_LV",
        "EMP_MT",
        "EMP_NL",
        "EMP_NO",
        "EMP_PL",
        "EMP_PT",
        "EMP_RO",
        "EMP_RS",
        "EMP_SI",
        "EMP_SK",
        "HHCONS_AL",
        "HHCONS_AT",
        "HHCONS_BE",
        "HHCONS_CZ",
        "HHCONS_EE",
        "HHCONS_EL",
        "HHCONS_ES",
        "HHCONS_HR",
        "HHCONS_HU",
        "HHCONS_IE",
        "HHCONS_IS",
        "HHCONS_LT",
        "HHCONS_LU",
        "HHCONS_LV",
        "HHCONS_PL",
        "HHCONS_PT",
        "HHCONS_RO",
        "HHCONS_RS",
        "HHCONS_SK",
        "HHCONS_TR",
    ),
    "1996 Q1": (
        "HHCONS_BG",
        "HHCONS_CY",
        "HHCONS_DK",
        "HHCONS_IT",
        "HHCONS_NL",
        "HHCONS_SI",
    ),
    "2000 Q1": (
        "EMP_MK",
        "HHCONS_MK",
        "HHCONS_MT",
    ),
    "2006 Q1": (
        "EMP_ME",
        "HHCONS_ME",
    ),
}
# Older copies at FRED (from the OECD): first quarter, and how far, in percent, the gap to
# Eurostat's figures moves over the shared quarters. Consumption there includes non-profit
# institutions; employment is the labour force survey's. Other measures, so none is joined.
_OLDER_CONSUMPTION: dict[str, tuple[str, float]] = {
    "AT": ("1988 Q1", 2.7),
    "DK": ("1991 Q1", 7.0),
    "IT": ("1991 Q1", 3.1),
    "NL": ("1988 Q1", 4.2),
    "SI": ("1995 Q1", 2.4),
}
_OLDER_EMPLOYMENT: dict[str, tuple[str, float]] = {
    "AT": ("1969 Q1", 11.8),
    "BE": ("1983 Q2", 5.1),
    "DE": ("1962 Q1", 5.8),
    "DK": ("1990 Q1", 7.0),
    "EL": ("1989 Q1", 23.0),
    "IE": ("1989 Q1", 20.6),
    "PL": ("1992 Q2", 3.1),
    "SK": ("1993 Q2", 7.2),
}

# Consumption at current prices reaches further back than the volumes here.
_PRICES_FROM_1995 = {"BG", "CY", "DK", "IT", "MT", "NL", "SI"}


def _accounts_note(key: str, first: str) -> str:
    kind, geo = key.split("_")
    note = (
        f"Starts {first}. Eurostat asks countries for national accounts from 1995 only (its "
        "metadata, read 25 Dec 2026); "
        + (
            "current-price figures start in 1995 Q1 but are not volumes"
            if kind == "HHCONS" and geo in _PRICES_FROM_1995
            else "no other unit or adjustment in the table starts earlier"
        )
    )
    found = (_OLDER_CONSUMPTION if kind == "HHCONS" else _OLDER_EMPLOYMENT).get(geo)
    if found is None:
        return note + "."
    what = "consumption with non-profit bodies" if kind == "HHCONS" else "survey employment"
    return f"{note}. An OECD copy of {what} runs from {found[0]}, another measure, not joined."


HISTORY_NOTES.update(
    {
        f"ESTAT_{key}": _accounts_note(key, first)
        for first, keys in _ACCOUNTS_START.items()
        for key in keys
    }
)

# Domestic producer prices by country (Eurostat), first month held where it is after January 1990.
_PPI_START: dict[str, tuple[str, ...]] = {
    "1994-01": ("SK",),
    "1995-01": ("EA21", "FR"),
    "1996-01": ("AT",),
    "1998-01": (
        "HU",
        "LT",
        "SI",
    ),
    "2000-01": (
        "BG",
        "CY",
        "DK",
        "HR",
        "MT",
        "PL",
        "RO",
        "RS",
        "TR",
    ),
    "2001-01": (
        "LV",
        "MK",
    ),
    "2002-01": ("EE",),
    "2010-01": ("ME",),
    "2014-01": ("AL",),
}
# OECD copies that start earlier but do not follow Eurostat's figures: first month, and how far
# (percent) the ratio of the two moves in the first 60 shared months. None is joined.
_OLDER_PPI: dict[str, tuple[str, float]] = {
    "DK": ("1985-01", 3.8),
    "EA21": ("1981-01", 1.7),
    "TR": ("1960-01", 14.7),
}
# OECD copies for manufacturing alone, another measure.
_OLDER_FACTORY_PRICES = {"FR": "1960-01", "HU": "1995-01", "PL": "1995-01", "SI": "1994-01"}


def _ppi_note(geo: str, first: str) -> str:
    note = (
        f"Starts {first}. Eurostat says these series typically go back to 2000 and only some "
        "countries send earlier years (its metadata, read 25 Dec 2026); no older base year there "
        "starts sooner"
    )
    if geo in _OLDER_PPI:
        since, gap = _OLDER_PPI[geo]
        return f"{note}. The OECD's copy starts {since} but drifts {gap}% from it; not joined."
    if geo in _OLDER_FACTORY_PRICES:
        since = _OLDER_FACTORY_PRICES[geo]
        return f"{note}. An OECD series for manufacturing alone starts {since}; not joined."
    return note + "."


HISTORY_NOTES["ESTAT_EA_PPI"] = (
    "Starts 1995-01. Home and export sales together. 1995 to 1999 are Eurostat's 19-member index "
    "on 2010 = 100; no version of the total starts earlier (read 25 Dec 2026)."
)
HISTORY_NOTES.update(
    {
        f"ESTAT_PPI_{geo}": _ppi_note(geo, first)
        for first, geos in _PPI_START.items()
        for geo in geos
    }
)
HISTORY_NOTES.update(
    {
        "OECD_GDP_YOY_CHN": (
            "Starts 1993 Q1: the statistics office says its quarterly GDP is comparable from the "
            "first quarter of 1992, so growth on a year earlier begins in 1993 (read 26 Dec 2026)."
        ),
        "NBS_INDUSTRIAL_OUTPUT_YOY": (
            "Starts January 1999. This group of firms, those above a sales threshold, was defined "
            "in 1998 (yearbook 2012), so growth on a year earlier begins in 1999. January is empty "
            "in most years: the office publishes January and February together, held in February."
        ),
        "NBS_RETAIL_SALES": (
            "Starts January 1993: earlier figures measure retail sales of commodities, another "
            "definition (yearbook 2009). January and February are published as one sum since "
            "2012 and split here into equal halves."
        ),
    }
)

# The 20 main currencies' gaps, checked on 26 Dec 2026 (rule 40).
HISTORY_NOTES.update(
    {
        "IMF_IIP_NET_CHN": (
            "Starts 2010 Q4: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 2004, a lower frequency, so they are not joined "
            "(rule 16). No document stating why quarters begin in 2010 was found; annual "
            "figures begin 2004."
        ),
        "IMF_IIP_ASSETS_CHN": (
            "Starts 2010 Q4: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 2004, a lower frequency, so they are not joined "
            "(rule 16). No document stating why quarters begin in 2010 was found; annual "
            "figures begin 2004."
        ),
        "IMF_IIP_LIABILITIES_CHN": (
            "Starts 2010 Q4: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 2004, a lower frequency, so they are not joined "
            "(rule 16). No document stating why quarters begin in 2010 was found; annual "
            "figures begin 2004."
        ),
        "IMF_IIP_NET_HKG": (
            "Starts 2010 Q1: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 2000, a lower frequency, so they are not joined "
            "(rule 16). No document stating why quarters begin in 2010 was found; annual "
            "figures begin 2000."
        ),
        "IMF_IIP_ASSETS_HKG": (
            "Starts 2010 Q1: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 2000, a lower frequency, so they are not joined "
            "(rule 16). No document stating why quarters begin in 2010 was found; annual "
            "figures begin 2000."
        ),
        "IMF_IIP_LIABILITIES_HKG": (
            "Starts 2010 Q1: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 2000, a lower frequency, so they are not joined "
            "(rule 16). No document stating why quarters begin in 2010 was found; annual "
            "figures begin 2000."
        ),
        "IMF_IIP_NET_KOR": (
            "Starts 1994 Q4: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 1994, a lower frequency, so they are not joined "
            "(rule 16). The Bank of Korea first compiled these figures for the "
            "fourth quarter of 1994."
        ),
        "IMF_IIP_ASSETS_KOR": (
            "Starts 1994 Q4: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 1994, a lower frequency, so they are not joined "
            "(rule 16). The Bank of Korea first compiled these figures for the "
            "fourth quarter of 1994."
        ),
        "IMF_IIP_LIABILITIES_KOR": (
            "Starts 1994 Q4: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 1994, a lower frequency, so they are not joined "
            "(rule 16). The Bank of Korea first compiled these figures for the "
            "fourth quarter of 1994."
        ),
        "IMF_IIP_NET_MEX": (
            "Starts 2009 Q1: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 2001, a lower frequency, so they are not joined "
            "(rule 16). No document stating why quarters begin in 2009 was found; annual "
            "figures begin 2001."
        ),
        "IMF_IIP_ASSETS_MEX": (
            "Starts 2009 Q1: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 2001, a lower frequency, so they are not joined "
            "(rule 16). No document stating why quarters begin in 2009 was found; annual "
            "figures begin 2001."
        ),
        "IMF_IIP_LIABILITIES_MEX": (
            "Starts 2009 Q1: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 2001, a lower frequency, so they are not joined "
            "(rule 16). No document stating why quarters begin in 2009 was found; annual "
            "figures begin 2001."
        ),
        "IMF_IIP_NET_BRA": (
            "Starts 2001 Q4: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 2001, a lower frequency, so they are not joined "
            "(rule 16). The Central Bank of Brazil's own position series begin 31 "
            "December 2001 (dadosabertos.bcb.gov.br)."
        ),
        "IMF_IIP_ASSETS_BRA": (
            "Starts 2001 Q4: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 2001, a lower frequency, so they are not joined "
            "(rule 16). The Central Bank of Brazil's own position series begin 31 "
            "December 2001 (dadosabertos.bcb.gov.br)."
        ),
        "IMF_IIP_LIABILITIES_BRA": (
            "Starts 2001 Q4: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 2001, a lower frequency, so they are not joined "
            "(rule 16). The Central Bank of Brazil's own position series begin 31 "
            "December 2001 (dadosabertos.bcb.gov.br)."
        ),
        "IMF_IIP_NET_ZAF": (
            "Starts 2014 Q1: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 1956, a lower frequency, so they are not joined "
            "(rule 16). The Reserve Bank's own quarterly tables were not read; annual "
            "figures begin 1956."
        ),
        "IMF_IIP_ASSETS_ZAF": (
            "Starts 2014 Q1: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 1956, a lower frequency, so they are not joined "
            "(rule 16). The Reserve Bank's own quarterly tables were not read; annual "
            "figures begin 1956."
        ),
        "IMF_IIP_LIABILITIES_ZAF": (
            "Starts 2014 Q1: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 1956, a lower frequency, so they are not joined "
            "(rule 16). The Reserve Bank's own quarterly tables were not read; annual "
            "figures begin 1956."
        ),
        "IMF_IIP_NET_MYS": (
            "Starts 2015 Q1: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 1980, a lower frequency, so they are not joined "
            "(rule 16). The Department of Statistics' quarterly releases begin with the "
            "first quarter of 2015 (archive on dosm.gov.my)."
        ),
        "IMF_IIP_ASSETS_MYS": (
            "Starts 2015 Q1: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 1980, a lower frequency, so they are not joined "
            "(rule 16). The Department of Statistics' quarterly releases begin with the "
            "first quarter of 2015 (archive on dosm.gov.my)."
        ),
        "IMF_IIP_LIABILITIES_MYS": (
            "Starts 2015 Q1: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 1980, a lower frequency, so they are not joined "
            "(rule 16). The Department of Statistics' quarterly releases begin with the "
            "first quarter of 2015 (archive on dosm.gov.my)."
        ),
        "IMF_CURRENT_ACCOUNT_HKG": (
            "Starts 1999 Q1: the Census and Statistics Department compiles the quarterly "
            "account from the first quarter of 1999 and the annual account from 1998 "
            "(read 26 Dec 2026)."
        ),
        "IMF_CURRENT_ACCOUNT_MYS": (
            "Starts 1999 Q1: checked 26 Dec 2026, the IMF's quarterly figures begin then "
            "and its annual figures in 1974, a lower frequency, so they are not joined "
            "(rule 16). No document stating why was found."
        ),
        "IMF_TRADE_BALANCE_HKG": (
            "Starts 1999 Q1: the Census and Statistics Department compiles the quarterly "
            "account from the first quarter of 1999 and the annual account from 1998 "
            "(read 26 Dec 2026)."
        ),
        "IMF_RESERVES_XGOLD_HKG": (
            "Starts December 1996: checked 26 Dec 2026, the IMF has only single year-ends and "
            "quarters before, from December 1990. No document stating why was found."
        ),
        "IMF_BROAD_MONEY_MYS": (
            "Starts December 2001: checked 26 Dec 2026, no Malaysian money measure at the "
            "IMF begins earlier. Open: read Bank Negara Malaysia's own older tables."
        ),
        "IMF_EMPLOYMENT_ZAF": (
            "Starts 2000 Q1: checked 26 Dec 2026, annual figures begin in 1994 and are a "
            "lower frequency. Before 2008 the source holds two quarters a year, the first "
            "and the third."
        ),
        "OECD_M3_SA_KOR": (
            "Starts November 2003: the Bank of Korea redefined M2 in late 2025, leaving "
            "out fund shares. Older copies from 1970 and 1980 use other definitions (about 9% "
            "and 43% higher), so they are not joined (compared 26 Dec 2026)."
        ),
        "OECD_M3_BRA": (
            "Starts July 1994, the month the real was introduced; older figures are in "
            "former currencies and an older definition (checked 26 Dec 2026)."
        ),
        "OECD_RETAIL_KOR": (
            "Starts January 1995: checked 26 Dec 2026, no monthly source begins earlier; "
            "quarterly growth exists from 1990, a lower frequency, not joined."
        ),
        "OECD_RETAIL_BRA": (
            "Starts January 2000, when the retail survey became national; from 1995 it "
            "covered only the Rio de Janeiro area (checked 26 Dec 2026)."
        ),
        "OECD_TRADE_BALANCE_CHN": (
            "Starts 1998 Q1: checked 26 Dec 2026, the IMF's quarters begin in 2005 and "
            "its annual figures in 1982, a lower frequency, not joined (rule 16)."
        ),
        "OECD_EMPLOYMENT_MEX": (
            "Starts 2005 Q1, when the present labour survey (ENOE) replaced the former "
            "surveys, which had another design (checked 26 Dec 2026)."
        ),
        "OECD_BCI_BALANCE_CAN": (
            "Starts 1998 Q3: checked 26 Dec 2026, the OECD and FRED hold nothing older "
            "and give no reason."
        ),
        "OECD_BCI_BALANCE_IND": (
            "Starts 2000 Q2: checked 26 Dec 2026, the OECD and FRED hold nothing older; "
            "single survey questions begin one quarter earlier."
        ),
        "OECD_CCI_BALANCE_BRA": (
            "Starts June 1994: checked 26 Dec 2026, the OECD and FRED hold nothing older "
            "and give no reason."
        ),
        "OECD_UNEMPLOYMENT_CHE": (
            "Starts 2010 Q1: the labour force survey has been quarterly since then; from "
            "1991 to 2009 it was held in the second quarter only (Federal Statistical "
            "Office, read 26 Dec 2026)."
        ),
    }
)
MATCHES.update(
    {
        **{
            f"OECD_M3_{area}": _close("Broad money M3; the US series is M2.")
            for area in ("SWE", "DNK", "MEX", "BRA", "ZAF")
        },
        "IMF_PPI_CHE": _close(
            "The national producer price index as sent to the IMF; the US series is final demand."
        ),
        "IMF_BROAD_MONEY_MYS": _close("The IMF's broad money; the US series is M2."),
        "OECD_IP_ZAF": _close("Manufacturing only; the US series adds mining and utilities."),
    }
)
HISTORY_NOTES.update(
    {
        "EIA_GAS_STORAGE": (
            "Starts 2010: the EIA's weekly data service begins on 1 January 2010 for every "
            "region. The EIA also has month-end stocks from 1973, a different measure, not joined."
        ),
        "EIA_WORLD_OIL_SUPPLY": (
            "Starts 1993: the EIA's monthly world total for all liquids begins in January 1993, in "
            "this outlook and in its international data. Crude oil alone goes back to 1973."
        ),
        "EIA_OECD_OIL_STOCKS": (
            "Starts 2003: the EIA's monthly outlook begins in January 2003 for these stocks."
        ),
        "EIA_OPEC_SPARE_CAPACITY": (
            "Starts 1993: the EIA's monthly outlook begins in January 1993 for this measure."
        ),
        "EIA_OPEC_CRUDE_OUTPUT": (
            "Starts 1993: the EIA's monthly outlook begins in January 1993 for OPEC's output."
        ),
        "WB_PRICE_IRON_ORE": (
            "Starts 2006: before that the file holds yearly contract prices in US cents per 1% of "
            "iron, a different unit from the spot price in dollars per ton, so they are left out."
        ),
    }
)
HISTORY_NOTES.update(HISTORY)
MATCHES.update({series_id: _close(what) for series_id, what in DIFFERS.items()})
HISTORY_NOTES.update(OUTLOOK_HISTORY)
MATCHES.update({series_id: _close(what) for series_id, what in OUTLOOK_DIFFERS.items()})
HISTORY_NOTES.update(
    {
        "OECD_BCI_CHL": (
            "Starts November 2003, when the monthly survey behind it (IMCE, by ICARE and "
            "Universidad Adolfo Ibanez) was first held. The OECD's archive begins in the same "
            "month (checked 26 Dec 2026)."
        ),
        "OECD_CCI_CHL": (
            "Starts March 2002: the survey behind it (IPEC, by Adimark) became monthly in 2002. It "
            "was yearly from 1981 and quarterly from 1986, a lower frequency, not joined. The "
            "OECD's archive begins in the same month (checked 26 Dec 2026)."
        ),
        "OECD_CCI_COL": (
            "Starts November 2001, when Fedesarrollo held its first consumer survey. The OECD's "
            "archive begins in the same month (checked 26 Dec 2026)."
        ),
        "OECD_CLI_IDN": (
            "Starts January 1994: one of the parts the OECD builds it from, a monthly tax series, "
            "begins in that month in its archive, and so does the archived index (checked "
            "26 Dec 2026)."
        ),
        "CSD_BUSINESS_SITUATION": (
            "Starts 2009 Q1: the Department's first percentages, when the survey moved "
            "to the present industry classification. The releases read for 2007 Q4 to 2008 Q4 give "
            "words only (checked 26 Dec 2026). To 2011 Q4 the figures come from the press "
            "releases, then from table 330-41001."
        ),
    }
)
MATCHES.update(
    {
        "CSD_BUSINESS_SITUATION": _close(
            "Net balance of all large firms' outlook for the coming quarter; the shared series is "
            "manufacturing, as an index around 100."
        ),
    }
)
HISTORY_NOTES["NBU_BUSINESS_OUTLOOK"] = (
    "Starts 2008 Q2: the index averages five questions, and the one on construction spending was "
    "first asked then. The survey itself began in 2006 (the National Bank's long file, checked "
    "26 Dec 2026)."
)
MATCHES["NBU_BUSINESS_OUTLOOK"] = _close(
    "All sectors, the next 12 months; the shared series is manufacturing."
)

_WTO_VOLUME_START = (
    "Starts 2005 Q1, the first quarter in the WTO's quarterly volume table. Open: quarterly "
    "volumes before 2005 were not searched for at other producers."
)
_WTO_TARIFF_START = (
    "The WTO's yearly averages begin in 2005 or later. Open: tariffs before then were not searched "
    "for elsewhere. A missing year is one for which the WTO shows no average; members notify their "
    "tariffs, and the WTO says some leave gaps."
)
HISTORY_NOTES.update(
    {
        w.id: _WTO_VOLUME_START if w.indicator.frequency == "Quarterly" else _WTO_TARIFF_START
        for w in WTO_SERIES
    }
)
HISTORY_NOTES["WTO_TARIFF_GBR"] = (
    "Starts 2021, the first year of the United Kingdom's own tariff; before that it applied the "
    "European Union's."
)
MATCHES.update(
    {
        w.id: _close("Every quarter is the WTO's own estimate, not a national statistic.")
        for w in WTO_SERIES
        if w.iso3 in ESTIMATED and w.indicator.frequency == "Quarterly"
    }
)
MATCHES["WTO_TARIFF_EMU"] = _close(
    "The European Union's common tariff, which the euro area applies with the other EU members."
)

# Gaps of the twenty currencies, 29 Dec 2026.
MATCHES.update(
    {
        "ESTAT_SERVICES_CH": _close(
            "Harmonised index, without owners' housing costs, and not seasonally adjusted."
        ),
        "ESTAT_SERVICES_NO": _close(
            "Harmonised index, without owners' housing costs, and not seasonally adjusted."
        ),
        "ESTAT_SERVICES_SE": _close(
            "Harmonised index, without owners' housing costs, and not seasonally adjusted."
        ),
        "ESTAT_SERVICES_DK": _close(
            "Harmonised index, without owners' housing costs, and not seasonally adjusted."
        ),
        "OECD_SERVICES_KOR": _close(
            "Not seasonally adjusted, and without imputed owners' rent as the US counts it."
        ),
        "ONS_D7F5": _close(
            "Not seasonally adjusted, and without imputed owners' rent as the US counts it."
        ),
        "ESTAT_ULC_NO": _close("The whole economy; the US series is manufacturing only."),
        "ESTAT_ULC_DK": _close("The whole economy; the US series is manufacturing only."),
        "OECD_ULC_JPN": _close("The whole economy; the US series is manufacturing only."),
        "OECD_ULC_AUS": _close("The whole economy; the US series is manufacturing only."),
        "ONS_LNNL": _close("The whole economy; the US series is manufacturing only."),
        "ESTAT_LCI_DK": _close(
            "Labour cost per hour worked; the US index holds the mix of jobs fixed."
        ),
        "ESTAT_WHOLESALE_SE": _close("An index of turnover; the US series is an amount."),
        "ESTAT_HHCONS_CH": _close("Includes the non-profit bodies serving households."),
        "IMF_HHCONS_JPN": _close("Includes the non-profit bodies serving households."),
        "IMF_HHCONS_KOR": _close("Includes the non-profit bodies serving households."),
        "IMF_HHCONS_MEX": _close("Includes the non-profit bodies serving households."),
        "IMF_HHCONS_BRA": _close("Includes the non-profit bodies serving households."),
        "IMF_HHCONS_ZAF": _close("Includes the non-profit bodies serving households."),
        "OECD_IR3_JPN": _close("The OECD's 3-month interbank rate, not a treasury bill yield."),
        "OECD_IR3_NOR": _close("The OECD's 3-month interbank rate, not a treasury bill yield."),
        "OECD_IR3_DNK": _close("The OECD's 3-month interbank rate, not a treasury bill yield."),
        "OECD_IR3_KOR": _close("The OECD's 3-month interbank rate, not a treasury bill yield."),
        "OECD_IR3_MEX": _close("The OECD's 3-month interbank rate, not a treasury bill yield."),
        "OECD_IR3_ZAF": _close(
            "The OECD's 3-month interbank rate, not a treasury bill yield. February 2022 reads "
            "below the policy rate and looks wrong at the source."
        ),
        "OECD_STARTS_JPN": _close("An index of dwellings started; the US series counts them."),
        "BCB_20540": _close(
            "All credit to companies from the financial system, earmarked loans included."
        ),
        "BCB_20570": _close(
            "All non-earmarked household credit: consumer loans, with a small part for homes "
            "and firms run by one person."
        ),
        "HKMA_M2_HKD": _close(
            "The Hong Kong dollar part of M2; deposits in foreign currency are left out."
        ),
        "CSD_MANUFACTURING_PRICES": _close("Manufacturing only, quarterly."),
        "BIS_TCGOVN_CN": _close("Debt at nominal value; the shared series is at market value."),
        "BIS_TCGOVN_MX": _close("Debt at nominal value; the shared series is at market value."),
        "BIS_TCGOVN_BR": _close("Debt at nominal value; the shared series is at market value."),
        "BIS_TCGOVN_ZA": _close("Debt at nominal value; the shared series is at market value."),
        "BIS_TCGOVN_HK": _close("Debt at nominal value; the shared series is at market value."),
        "BIS_TCGOVN_SG": _close("Debt at nominal value; the shared series is at market value."),
        "BIS_TCGOVN_MY": _close("Debt at nominal value; the shared series is at market value."),
    }
)
HISTORY_NOTES.update(
    {
        "ESTAT_SERVICES_CH": (
            "Starts December 2004, when the harmonised index of Switzerland begins. OPEN: the "
            "national index before then was not read."
        ),
        "ESTAT_SERVICES_NO": (
            "Starts December 1999, the first month of this grouping. OPEN: national indexes "
            "before then were not read."
        ),
        "ESTAT_SERVICES_SE": (
            "Starts December 1999, the first month of this grouping. OPEN: national indexes "
            "before then were not read."
        ),
        "ESTAT_SERVICES_DK": (
            "Starts December 1999, the first month of this grouping. OPEN: national indexes "
            "before then were not read."
        ),
        "ESTAT_ULC_NO": (
            "Starts 1995 Q1, as the quarterly accounts of the table do. OPEN: older national "
            "accounts were not joined."
        ),
        "ESTAT_ULC_DK": (
            "Starts 1995 Q1, as the quarterly accounts of the table do. OPEN: older national "
            "accounts were not joined."
        ),
        "ESTAT_LCI_DK": (
            "Starts 2001 Q1 in this table. OPEN: Statistics Denmark series before then were "
            "not read."
        ),
        "ESTAT_WHOLESALE_SE": (
            "Starts January 2000 in this table. OPEN: Statistics Sweden series before then "
            "were not read."
        ),
        "ESTAT_HHCONS_CH": (
            "Starts 1995 Q1 in this table. OPEN: the older Swiss accounts were not joined."
        ),
        "ESTAT_IPPI_CH": (
            "Starts May 2003 in this table. OPEN: the older Swiss index was not joined."
        ),
        "ESTAT_DEBTSEC_NO": (
            "Starts 2000 Q1 in this table. The steps up from 2008 Q4 to 2009 Q3 fit the bills "
            "the state issued to banks in exchange for covered bonds, an inference. OPEN: "
            "older figures were not read."
        ),
        "ESTAT_DEBTSEC_SE": "Starts 1996 Q1 in this table. OPEN: older figures were not read.",
        "OECD_IR3_JPN": (
            "Starts April 2002 at the OECD. OPEN: older interbank rates were not read."
        ),
        "OECD_IR3_KOR": "Starts January 1991 at the OECD. OPEN: older rates were not read.",
        "OECD_IR3_MEX": "Starts January 1997 at the OECD. OPEN: older rates were not read.",
        "IMF_HHCONS_JPN": "Starts 1994 Q1 at the IMF. OPEN: older accounts were not joined.",
        "IMF_HHCONS_BRA": (
            "Starts 1996 Q1, as the quarterly accounts of Brazil do. OPEN: older accounts "
            "were not joined."
        ),
        "IMF_HHCONS_MEX": "Starts 1993 Q1 at the IMF. OPEN: older accounts were not joined.",
        "IMF_HHCONS_ZAF": "Starts 1993 Q1 at the IMF. OPEN: older accounts were not joined.",
        "IMF_BOP_GCRE_HKG": (
            "Starts 1999 Q1, the first quarter the IMF serves. OPEN: yearly figures before "
            "then were not joined."
        ),
        "IMF_BOP_GDEB_HKG": (
            "Starts 1999 Q1, the first quarter the IMF serves. OPEN: yearly figures before "
            "then were not joined."
        ),
        "IMF_BOP_SCRE_HKG": (
            "Starts 1999 Q1, the first quarter the IMF serves. OPEN: yearly figures before "
            "then were not joined."
        ),
        "IMF_BOP_SDEB_HKG": (
            "Starts 1999 Q1, the first quarter the IMF serves. OPEN: yearly figures before "
            "then were not joined."
        ),
        "IMF_BOP_SBAL_HKG": (
            "Starts 1999 Q1, the first quarter the IMF serves. OPEN: yearly figures before "
            "then were not joined."
        ),
        "IMF_BOP_IN1BAL_HKG": (
            "Starts 1999 Q1, the first quarter the IMF serves. OPEN: yearly figures before "
            "then were not joined."
        ),
        "IMF_BOP_IN2BAL_HKG": (
            "Starts 1999 Q1, the first quarter the IMF serves. OPEN: yearly figures before "
            "then were not joined."
        ),
        "IMF_BOP_GCRE_MYS": (
            "Starts 1999 Q1, the first quarter the IMF serves. OPEN: yearly figures before "
            "then were not joined."
        ),
        "IMF_BOP_GDEB_MYS": (
            "Starts 1999 Q1, the first quarter the IMF serves. OPEN: yearly figures before "
            "then were not joined."
        ),
        "IMF_BOP_SCRE_MYS": (
            "Starts 1999 Q1, the first quarter the IMF serves. OPEN: yearly figures before "
            "then were not joined."
        ),
        "IMF_BOP_SDEB_MYS": (
            "Starts 1999 Q1, the first quarter the IMF serves. OPEN: yearly figures before "
            "then were not joined."
        ),
        "IMF_BOP_SBAL_MYS": (
            "Starts 1999 Q1, the first quarter the IMF serves. OPEN: yearly figures before "
            "then were not joined."
        ),
        "IMF_BOP_IN1BAL_MYS": (
            "Starts 1999 Q1, the first quarter the IMF serves. OPEN: yearly figures before "
            "then were not joined."
        ),
        "IMF_BOP_IN2BAL_MYS": (
            "Starts 1999 Q1, the first quarter the IMF serves. OPEN: yearly figures before "
            "then were not joined."
        ),
        "IMF_BOP_KABAL_HKG": (
            "Starts 1999 Q1, the first quarter the IMF serves. OPEN: yearly figures before "
            "then were not joined."
        ),
        "IMF_BOP_KABAL_MYS": (
            "Starts 2002 Q1 at the IMF, published as 0 until 2005 Q4. OPEN: older figures were "
            "not read."
        ),
        "BCB_20540": (
            "Starts March 2007, when the central bank's present credit statistics begin. "
            "OPEN: the older ones were not joined."
        ),
        "BCB_20570": (
            "Starts March 2007, when the central bank's present credit statistics begin. "
            "OPEN: the older ones were not joined."
        ),
        "HKMA_M2_HKD": (
            "Starts April 1997 in the table. Month-end levels swing when share offerings lock "
            "up deposits, as in January 2021. OPEN: older publications were not read."
        ),
        "CSD_MANUFACTURING_PRICES": (
            "Starts 2005 Q1 in the table. The rise of 2026 Q1 is in the Department's own "
            "release: prices rose in all major industries. OPEN: the older index was not "
            "read."
        ),
        "BIS_TCGOVN_CN": "Starts 1995 Q4 at the BIS. OPEN: older figures were not read.",
        "BIS_TCGOVN_MX": "Starts 1990 Q4 at the BIS. OPEN: older figures were not read.",
        "BIS_TCGOVN_BR": "Starts 1998 Q1 at the BIS. OPEN: older figures were not read.",
        "BIS_TCGOVN_HK": "Starts 1999 Q1 at the BIS. OPEN: older figures were not read.",
    }
)
MATCHES["DOSM_PPI"] = _close("Not seasonally adjusted, and goods only.")
MATCHES["DOSM_CORE_CPI"] = _close("Not seasonally adjusted; leaves out fresh food and set prices.")
HISTORY_NOTES.update(
    {
        "DOSM_LEADING_INDEX": (
            "Starts January 1991, the first month the portal holds. OPEN: older bulletins were "
            "not read."
        ),
        "DOSM_PPI": (
            "Starts January 2010 on the portal. OPEN: the older index on another base was not "
            "joined."
        ),
        "DOSM_IPI": (
            "Starts January 2015 on the portal. OPEN: the older index on another base was not "
            "joined."
        ),
        "DOSM_CORE_CPI": (
            "Starts January 2018 on the portal. OPEN: the rates published before then were not "
            "read."
        ),
    }
)
MATCHES["ESTAT_RETAIL_VALUE_NO"] = _close(
    "An index of retail turnover; restaurants, bars and motor vehicles are left out."
)
HISTORY_NOTES["ESTAT_RETAIL_VALUE_NO"] = (
    "Starts January 2000 in this table. OPEN: Statistics Norway series before then were not read."
)
MATCHES["DOSM_MANUFACTURING_PRICES"] = _close("Manufacturing only, and not seasonally adjusted.")
MATCHES["DOSM_REAL_CONSUMPTION"] = _close("Includes the non-profit bodies serving households.")
HISTORY_NOTES["DOSM_MANUFACTURING_PRICES"] = (
    "Starts January 2010 on the portal. OPEN: the older index on another base was not joined."
)
HISTORY_NOTES["DOSM_REAL_CONSUMPTION"] = (
    "Starts 2015 Q1 on the portal. OPEN: accounts on older base years were not joined."
)
MATCHES["SCB_BUSINESS_LOANS"] = _close(
    "Loans of banks and other monetary institutions, unadjusted."
)
MATCHES["SCB_CONSUMER_CREDIT"] = _close(
    "Consumer loans of banks and other monetary institutions only, unadjusted."
)
HISTORY_NOTES.update(
    dict.fromkeys(
        ("SCB_BUSINESS_LOANS", "SCB_CONSUMER_CREDIT"),
        "Starts January 2006, the first month of the table. OPEN: the older table was not joined.",
    )
)
MATCHES["BCB_7389"] = _close("Vehicles sold in number, not dealers' sales in money; unadjusted.")
MATCHES["SCB_CAR_REGISTRATIONS"] = _close(
    "New cars registered in number, not dealers' sales in money; unadjusted."
)
MATCHES["SCB_UNEMPLOYMENT_DURATION"] = _close("Ages 15 to 74, unadjusted, and noisy by month.")
HISTORY_NOTES["BCB_7389"] = "Starts February 1990, the first month the central bank serves."
HISTORY_NOTES["SCB_UNEMPLOYMENT_DURATION"] = (
    "Starts January 2005 in this table. OPEN: the older survey was not joined."
)
MATCHES["ESTAT_ULC_CH"] = _close(
    "The whole economy and per person, not per hour; the US series is manufacturing only."
)
HISTORY_NOTES["ESTAT_ULC_CH"] = HISTORY_NOTES["ESTAT_ULC_NO"]
MATCHES["CSD_INDUSTRIAL_PRODUCTION"] = _close("Manufacturing only, quarterly.")
MATCHES["CSD_PAYROLL_PER_PERSON"] = _close(
    "Pay per person with bonuses, so it peaks each first quarter; no fixed mix of jobs."
)
MATCHES["CSD_WHOLESALE_RECEIPTS"] = _close("An index of receipts, quarterly and unadjusted.")
MATCHES["CSD_UNEMPLOYMENT_DURATION"] = _close("The median in days, quarterly; not mean weeks.")
HISTORY_NOTES["CSD_INDUSTRIAL_PRODUCTION"] = (
    "Starts 2005 Q1 in the table. OPEN: the index on the older industry grouping was not read."
)
HISTORY_NOTES["CSD_PAYROLL_PER_PERSON"] = (
    "Starts 2004 Q1 in the table. OPEN: the index on the older industry grouping was not read."
)
HISTORY_NOTES["CSD_WHOLESALE_RECEIPTS"] = (
    "Starts 2005 Q1 in the table. OPEN: the index on the older industry grouping was not read."
)

# 29 Dec 2026: loaded with a warning at the owner's choice. A large move whose cause was not read is
# named in the note, so a reader sees it beside the figure.
MATCHES |= {s.id: _weak(f"{s.note[:-1]}; proxy for {s.shared}.") for s in STAND_INS}
PROXY_FOR |= {s.id: (s.country, s.shared) for s in STAND_INS}
MATCHES |= {
    "ONS_FZLT": _close(
        "Pay and other labour costs per hour; it moves with the mix of jobs, which the US "
        "index holds fixed."
    ),
    "ONS_NMFX": _close(
        "Net interest of central government; it swings by billions a month as inflation-linked"
        " debt is revalued."
    ),
    "ONS_J5C4": _close("An index of retail sales with fuel; restaurants are left out."),
    "ESTAT_MOTOR_TRADE_NO": _close(
        "Turnover of the motor trade, repairs included. It moves by up to 44% in a month, "
        "no cause was read."
    ),
    "ESTAT_MOTOR_TRADE_DK": _close(
        "Turnover of the motor trade, repairs included. It moves by up to 33% in a month, "
        "no cause was read."
    ),
    "ESTAT_WHOLESALE_NO": _close("An index of turnover, not an amount."),
    "ESTAT_WHOLESALE_DK": _close(
        "An index of turnover, not an amount; rises 23.8% in January 2011, no cause was read."
    ),
    "ESTAT_RETAIL_VALUE_DK": _close(
        "An index of retail turnover; restaurants and cars are left out. Falls 9.5% in April "
        "2010, no cause was read."
    ),
    "ESTAT_LCI_NO": _close(
        "Labour cost per hour with no fixed mix of jobs. Moves +11.7% in 1999 Q3 and -8.2% in "
        "2015 Q1, no cause was read."
    ),
    "BSI.M.DK.N.A.A20.A.1.U6.2240.Z01.E": _close(
        "The stock of bank loans to companies, in euro. Falls 5.4% in January 2025, no cause "
        "was read."
    ),
    "BSI.M.DK.N.A.A21.A.1.U6.2250.Z01.E": _close(
        "Consumer loans of banks only, in euro. Rises 18.3% in October 2013, no cause was read."
    ),
    "CISS.D.GB.Z0Z.4F.EC.SS_CIN.IDX": _close(
        "The ECB's composite index for the UK, the same measure as the euro area's; not a UK "
        "producer."
    ),
    "OECD_IR3_CHN": _close("A 3-month interbank rate, not a government bill."),
    "OECD_PERMITS_ZAF": _close(
        "An index of homes permitted. Rises 51% in July 2019, no cause was read."
    ),
    "OECD_STARTS_DNK": _close(
        "An index of homes begun, not a number; it doubles in some single months (2010, 2013, "
        "2025), no cause was read."
    ),
    "OECD_ULC_KOR": _close(
        "The whole economy; the US series is manufacturing only. Falls 11.6% in 2000 Q1 and "
        "6.8% in 2008 Q1 and stays lower, no cause was read."
    ),
    "IMF_YIELD_MYS": _close(
        "A government bond yield whose maturity the IMF does not state; taken as the long bond."
    ),
    "FSO_CAR_REGISTRATIONS": _close(
        "New cars registered in number, not dealers' sales in money; unadjusted."
    ),
    "BCB_4607": _close(
        "Net of interest received, federal government only; unadjusted and very uneven by month."
    ),
    "BCB_10844": _close(
        "An index QuFin joins from monthly changes published with two decimals; unadjusted."
    ),
    "DOSM_MOTOR_TRADE": _close(
        "Sales of the motor trade with parts and repair; unadjusted, from 2018."
    ),
    "DOSM_WHOLESALE": _close("Unadjusted, from 2018."),
    "DOSM_RETAIL_SALES": _close("Restaurants are left out; unadjusted, from 2018."),
    "DATAGOVMY_DEBT_SERVICE": _close(
        "Debt service charges of the federal government, quarterly; published about two "
        "quarters late."
    ),
    "SCB_HOUSING_STARTS": _close("Two building types added together, quarterly and unadjusted."),
    "SCB_FACTORY_ORDERS": _close(
        "An index that includes mining, unadjusted. Rises 47% in June 2026, no cause was read."
    ),
    "SCB_RETAIL_SALES": _close(
        "An index of retail sales without fuel; restaurants are left out. Unadjusted."
    ),
    "STATSNZ_GOVERNMENT_INTEREST": _close(
        "Interest payable in the national accounts, quarterly; experimental, from 2016."
    ),
    "HKMA_BUSINESS_LOANS": _close(
        "Loans for use in Hong Kong less loans to individuals, quarterly; trade finance is "
        "left out."
    ),
    "HKMA_CONSUMER_CREDIT": _close(
        "Card advances and other private loans, housing left out, quarterly; includes lending "
        "against wealth."
    ),
}
HISTORY_NOTES |= {
    "BSI.M.DK.N.A.A20.A.1.U6.2240.Z01.E": (
        "Starts January 2003, the first period the ECB lists. OPEN: older national central bank "
        "figures were not read or joined."
    ),
    "BSI.M.DK.N.A.A21.A.1.U6.2250.Z01.E": (
        "Starts January 2003, the first period the ECB lists. OPEN: older national central bank "
        "figures were not read or joined."
    ),
    "SNB_MACHINERY_ORDERS": (
        "Starts January 1991, the first period the Swiss National Bank lists. OPEN: older Swiss "
        "National Bank publications were not read."
    ),
    "SNB_UNSECURED_LOANS": (
        "Starts March 2009, the first period the Swiss National Bank lists. OPEN: older Swiss "
        "National Bank publications were not read."
    ),
    "CSD_FACTORY_ORDERS_ON_HAND": (
        "Starts January 2012, the first period C&SD lists. OPEN: older C&SD reports were not read."
    ),
    "HKMA_BUSINESS_LOANS": (
        "Starts October 2018, the first period the HKMA lists. OPEN: the older workbook uses a "
        "sector grouping replaced in December 2018 and is not joined."
    ),
    "HKMA_CONSUMER_CREDIT": (
        "Starts October 2018, the first period the HKMA lists. OPEN: the older workbook uses a "
        "sector grouping replaced in December 2018 and is not joined."
    ),
    "ONS_FZLT": (
        "Starts January 1997, the first period the ONS lists. OPEN: older ONS publications were "
        "not read."
    ),
    "ONS_NMFX": (
        "Starts April 1997, the first period the ONS lists. OPEN: older ONS publications were not"
        " read."
    ),
    "ONS_YBWI": (
        "Starts April 1992, the first period the ONS lists. OPEN: older ONS publications were not"
        " read."
    ),
    "ONS_J5C4": (
        "Starts January 1996, the first period the ONS lists. OPEN: older ONS publications were "
        "not read."
    ),
    "ESTAT_MOTOR_TRADE_NO": (
        "Starts January 2015, the first period Eurostat lists. OPEN: older national statistics "
        "were not read or joined."
    ),
    "ESTAT_WHOLESALE_NO": (
        "Starts January 2015, the first period Eurostat lists. OPEN: older national statistics "
        "were not read or joined."
    ),
    "ESTAT_MOTOR_TRADE_DK": (
        "Starts January 2000, the first period Eurostat lists. OPEN: older national statistics "
        "were not read or joined."
    ),
    "ESTAT_WHOLESALE_DK": (
        "Starts January 2000, the first period Eurostat lists. OPEN: older national statistics "
        "were not read or joined."
    ),
    "ESTAT_RETAIL_VALUE_DK": (
        "Starts January 2000, the first period Eurostat lists. OPEN: older national statistics "
        "were not read or joined."
    ),
    "ESTAT_LCI_NO": (
        "Starts January 1996, the first period Eurostat lists. OPEN: older national statistics "
        "were not read or joined."
    ),
    "ESTAT_LTU_RATE_CH": (
        "Starts April 2009, the first period Eurostat lists. OPEN: older national statistics were"
        " not read or joined."
    ),
    "ESTAT_LTU_RATE_NO": (
        "Starts January 2009, the first period Eurostat lists. OPEN: older national statistics "
        "were not read or joined."
    ),
    "ESTAT_LTU_RATE_DK": (
        "Starts January 2009, the first period Eurostat lists. OPEN: older national statistics "
        "were not read or joined."
    ),
    "ESTAT_OPERATING_SURPLUS_CH": (
        "Starts January 1995, the first period Eurostat lists. OPEN: older national statistics "
        "were not read or joined."
    ),
    "ESTAT_COMPENSATION_CH": (
        "Starts January 1995, the first period Eurostat lists. OPEN: older national statistics "
        "were not read or joined."
    ),
    "ESTAT_OPERATING_SURPLUS_DK": (
        "Starts January 1999, the first period Eurostat lists. OPEN: older national statistics "
        "were not read or joined."
    ),
    "ESTAT_HH_INCOME_DK": (
        "Starts January 1999, the first period Eurostat lists. OPEN: older national statistics "
        "were not read or joined."
    ),
    "OECD_IR3_CHN": (
        "Starts June 1997, the first period the OECD lists. The OECD serves no value for January "
        "2006. OPEN: older national statistics were not read or joined."
    ),
    "OECD_PERMITS_ZAF": (
        "Starts January 1993, the first period the OECD lists. OPEN: older national statistics "
        "were not read or joined."
    ),
    "OECD_CA_MEX": (
        "Starts January 2006, the first period the OECD lists. OPEN: older national statistics "
        "were not read or joined."
    ),
    "IMF_YIELD_MYS": (
        "Starts February 1992, the first period the IMF lists. OPEN: older national figures were "
        "not read."
    ),
    "IMF_BOP_KABAL_MEX": (
        "The IMF serves no value for the eight quarters of 1994 and 1995, and publishes 0 in every "
        "other quarter before 2002, kept as published. OPEN: the reasons were not found."
    ),
    "STATSNZ_GOVERNMENT_INTEREST": (
        "Starts April 2016, the first period Stats NZ lists. OPEN: older Stats NZ tables were not"
        " read or joined."
    ),
    "STATSNZ_OPERATING_SURPLUS": (
        "Starts April 2016, the first period Stats NZ lists. OPEN: older Stats NZ tables were not"
        " read or joined."
    ),
    "STATSNZ_BUSINESS_DEBT": (
        "Starts April 2016, the first period Stats NZ lists. OPEN: older Stats NZ tables were not"
        " read or joined."
    ),
    "STATSNZ_HOUSEHOLD_DEBT": (
        "Starts April 2016, the first period Stats NZ lists. OPEN: older Stats NZ tables were not"
        " read or joined."
    ),
    "STATSNZ_HOUSEHOLD_INCOME": (
        "Starts April 2016, the first period Stats NZ lists. OPEN: older Stats NZ tables were not"
        " read or joined."
    ),
    "STATSNZ_FACTORY_SALES": (
        "Starts January 1995, the first period Stats NZ lists. OPEN: older Stats NZ tables were "
        "not read or joined."
    ),
    "STATSNZ_NONTRADABLE_PRICES": (
        "Starts April 1999, the first period Stats NZ lists. OPEN: older Stats NZ tables were not"
        " read or joined."
    ),
    "DOSM_MOTOR_TRADE": (
        "Starts January 2018, the first period data.gov.my lists. OPEN: older Department of "
        "Statistics reports were not read or joined."
    ),
    "DOSM_WHOLESALE": (
        "Starts January 2018, the first period data.gov.my lists. OPEN: older Department of "
        "Statistics reports were not read or joined."
    ),
    "DOSM_RETAIL_SALES": (
        "Starts January 2018, the first period data.gov.my lists. OPEN: older Department of "
        "Statistics reports were not read or joined."
    ),
    "DOSM_RETAIL_VOLUME": (
        "Starts January 2018, the first period data.gov.my lists. OPEN: older Department of "
        "Statistics reports were not read or joined."
    ),
    "DOSM_EMPLOYMENT": (
        "Starts January 2010, the first period data.gov.my lists. OPEN: older Department of "
        "Statistics reports were not read or joined."
    ),
    "DATAGOVMY_DEBT_SERVICE": (
        "Starts January 1999, the first period data.gov.my lists. OPEN: older Department of "
        "Statistics reports were not read or joined."
    ),
    "DOSM_LTU_SHARE": (
        "Starts January 2016, the first period data.gov.my lists. OPEN: older Department of "
        "Statistics reports were not read or joined."
    ),
    "DOSM_MEDIAN_WAGE": (
        "Starts January 2022, the first period data.gov.my lists. OPEN: older Department of "
        "Statistics reports were not read or joined."
    ),
    "DOSM_SERVICES_PRODUCER_PRICES": (
        "Starts January 2015, the first period data.gov.my lists. OPEN: older Department of "
        "Statistics reports were not read or joined."
    ),
    "DOSM_SERVICES_WAGES": (
        "Starts January 2019, the first period data.gov.my lists. OPEN: older Department of "
        "Statistics reports were not read or joined."
    ),
    "SCB_FACTORY_ORDERS": (
        "Starts January 2000, the first period Statistics Sweden lists. OPEN: older Statistics "
        "Sweden tables were not read or joined."
    ),
    "SCB_PROPERTY_PRICE_RATIO": (
        "Starts January 1994, the first period Statistics Sweden lists. OPEN: older Statistics "
        "Sweden tables were not read or joined."
    ),
    "SCB_OPERATING_SURPLUS": (
        "Starts January 1993, the first period Statistics Sweden lists. OPEN: older Statistics "
        "Sweden tables were not read or joined."
    ),
    "SCB_HOUSEHOLD_INCOME": (
        "Starts January 1993, the first period Statistics Sweden lists. OPEN: older Statistics "
        "Sweden tables were not read or joined."
    ),
    "SCB_MANUAL_LABOUR_COST": (
        "Starts January 2008, the first period Statistics Sweden lists. OPEN: older Statistics "
        "Sweden tables were not read or joined."
    ),
    "BCB_4607": (
        "Starts January 1999, the first period the central bank of Brazil lists. OPEN: older "
        "figures of the producer were not read."
    ),
    "BCB_10844": (
        "Starts January 1991, the first period the central bank of Brazil lists. OPEN: older "
        "figures of the producer were not read."
    ),
    "BCB_29023": (
        "Starts March 2003, the first period the central bank of Brazil lists. OPEN: older "
        "figures of the producer were not read."
    ),
    "FSO_CAR_REGISTRATIONS": (
        "Starts January 2005, the first period the Federal Statistical Office lists. OPEN: older "
        "Federal Statistical Office tables were not read or joined."
    ),
}

MATCHES["BOJ_PPI"] = _close(
    "All goods firms sell to each other at home, farm goods and power included."
)

MATCHES.update(
    {
        "BANXICO_CORE_CPI": _close(
            "Processed food, drink and tobacco stay in; farm goods, energy and prices set by "
            "government are out. Not seasonally adjusted."
        ),
        "BANXICO_SERVICES_CPI": _close(
            "Core services: housing, school fees and other services. Not seasonally adjusted."
        ),
        "BANXICO_BUSINESS_LOANS": _close(
            "Loans being repaid on time, commercial banks only, the self-employed included; "
            "unadjusted."
        ),
        "BANXICO_CONSUMER_CREDIT": _close(
            "Loans being repaid on time, commercial banks only; unadjusted."
        ),
        "BANXICO_UNIT_LABOUR_COST": _close(
            "Factories only, as in the US, but unadjusted: it jumps each December. "
            "Compare with the same month a year before."
        ),
        "BANXICO_FACTORY_PAY": _close(
            "Factory pay per person with bonuses, so it jumps each May and December; no fixed mix "
            "of jobs. Compare with the same month a year before."
        ),
        "BANXICO_DEBT_INTEREST": _close(
            "Worked out by month from a running yearly total. Includes fees and support for "
            "debtors: 3% of the total in 2026, 25% in 2002. Uneven from month to month."
        ),
    }
)
HISTORY_NOTES.update(
    {
        **dict.fromkeys(
            ("BANXICO_BUSINESS_LOANS", "BANXICO_CONSUMER_CREDIT"),
            "Starts December 1994, when the bank's present credit statistics begin; its three "
            "older tables start then too.",
        ),
        "BANXICO_YIELD_2Y": (
            "Starts 13 October 2022, the first day the Bank of Mexico lists for 2-year bills. Its "
            "3-year bonds and the OECD's bonds of up to 2 years are other maturities, not joined."
        ),
        **dict.fromkeys(
            ("BANXICO_UNIT_LABOUR_COST", "BANXICO_FACTORY_PAY"),
            "Starts January 2007, when the monthly factory survey behind it begins. The "
            "OECD has older figures by other methods; not joined.",
        ),
    }
)

MATCHES["OECD_HOURLY_PAY_MEX"] = _weak(
    "Pay per hour in factories, seasonally adjusted; the Bank of Mexico's series is pay per person "
    "from 2007. Use it for the years before. It steps up 9.5% in July 2021, which overstates pay "
    "growth until June 2022; no cause was read. Not joined to the bank's series."
)
PROXY_FOR["OECD_HOURLY_PAY_MEX"] = ("MX", "employment_cost_index")

# Labour cost and other gaps filled on 29 Dec 2026.
MATCHES.update(
    {
        **{
            f"ESTAT_LCI_{HICP_GEO[iso2]}": _close(
                "Labour cost per hour worked; the US index holds the mix of jobs fixed."
            )
            for iso2 in LABOUR_COST_ECONOMIES
        },
        "IMF_POLICY_QAT": _close("As the IMF reports it from the central bank."),
        "CSD_EXPORT_VOLUME": _close(
            "Not seasonally adjusted: it falls at the Lunar New Year and jumps after it. Includes "
            "goods only passing through Hong Kong. Compare with the same month a year before."
        ),
        "CSD_IMPORT_VOLUME": _close(
            "Not seasonally adjusted: it falls at the Lunar New Year and jumps after it. Compare "
            "with the same month a year before."
        ),
    }
)
HISTORY_NOTES.update(
    {
        **{
            f"ESTAT_LCI_{HICP_GEO[iso2]}": (
                "Starts when Eurostat's table does for this economy; its unadjusted figures and "
                "its version with public services start no earlier than a year before. OPEN: "
                "national series before then were not read."
            )
            for iso2 in LABOUR_COST_ECONOMIES
        },
        "ESTAT_LCI_DE": (
            "Starts 1997 Q1. Germany's statistics office publishes its own index from 1997 Q3 "
            "only. Eurostat has 1996 for a wider measure with public services, which is not joined."
        ),
        "ESTAT_IP_BE": (
            "Starts January 2000 in Eurostat's table. OPEN: the OECD has yearly changes from 1956, "
            "not a level, and Belgium's own older index was not read."
        ),
        "BIS_SPP_CL": "Starts 2002 Q1, the first quarter the BIS holds for Chile's house prices.",
        "BIS_CBTA_IL": (
            "Starts 2001 Q4: the BIS gives zero for the first three quarters of 2001, which are "
            "not real values and are left out."
        ),
        "IMF_RGDP_IDN": (
            "Starts 2000 Q1 in the IMF's table. The OECD has an index from 1990 that stops in "
            "2023, in other units; the two were not joined."
        ),
        "IMF_RGDP_CHL": "Starts 1996 Q1, as Chile's quarterly accounts do at the IMF and the OECD.",
        "IMF_POLICY_QAT": "Starts June 2002, the first month the IMF holds. OPEN: no reason read.",
        **dict.fromkeys(
            ("ONS_BQKQ", "ONS_BQKO"),
            "Starts January 1997, the first month of the ONS's volume series; its quarterly "
            "figures start then too. OPEN: figures on older base years were not read.",
        ),
        **dict.fromkeys(
            ("CENSUS_REAL_EXPORTS", "CENSUS_REAL_IMPORTS"),
            "Starts January 1994, the first month of the Bureau's file. OPEN: earlier real "
            "figures were not read.",
        ),
        **dict.fromkeys(
            ("DOSM_EXPORT_VOLUME_SA", "DOSM_IMPORT_VOLUME_SA"),
            "Starts 2005 Q1, the first quarter the WTO holds. Before 2015 the department published "
            "the volumes by year only (1999 to 2014). OPEN: quarters before 2005 were not found.",
        ),
        **dict.fromkeys(
            ("STATSNZ_EXPORT_VOLUME", "STATSNZ_IMPORT_VOLUME"),
            "Starts 1990 Q2, the first quarter of the adjusted series in the release.",
        ),
    }
)

MATCHES["INEGI_PPI"] = _close(
    "Everything produced, exports, oil and services included; the US series is final demand. Not "
    "seasonally adjusted."
)
MATCHES["INEGI_PPI_MANUFACTURING"] = _close("Factories only, their exports included.")
HISTORY_NOTES.update(
    {
        "INEGI_PPI": (
            "Starts December 2003, the first month of the total with oil and services. OPEN: the "
            "Bank of Mexico's older index, which stops in June 2011, was not compared."
        ),
        **dict.fromkeys(
            ("INEGI_WHOLESALE_REVENUE", "INEGI_CAR_DEALER_REVENUE"),
            "Starts January 2008, the first month on the survey's 2018 base. OPEN: earlier bases "
            "were not read.",
        ),
    }
)

# The last pairs of 29 Dec 2026: waiting OECD series, Singapore, Korea, Chile and Malta.
HISTORY_NOTES["ESTAT_LCI_MT"] = (
    "Starts 2002 Q3. Malta's statistics office publishes this index only through Eurostat, which "
    "marks many of its quarters provisional."
)
for _iso3, _note in {
    "KOR": (
        "From the WTO, because the Bank of Korea gives its data key only to holders of a Korean "
        "phone, card or certificate."
    ),
    "CHL": (
        "Exports rise 7% in 2012 Q4 as the WTO publishes it. The World Bank and the IMF show a "
        "rise of 12%, and Chile's national accounts one of 4.7% after a fall of 4.3%."
    ),
}.items():
    for _flow in ("EXPORT",) if _iso3 == "CHL" else ("EXPORT", "IMPORT"):
        HISTORY_NOTES[f"WTO_{_flow}_VOLUME_{_iso3}"] += f" {_note}"
for _part in ("GOODS", "TRADE"):
    HISTORY_NOTES[f"OECD_{_part}_BALANCE_CHL"] = (
        "Starts 1991, the first year the IMF holds; its quarters fill the years before the OECD's "
        "2003. OPEN: 1990 was not found."
    )
    HISTORY_NOTES[f"OECD_{_part}_BALANCE_COL"] = (
        "Starts 1996, the first year the IMF holds; its quarters fill the years before the OECD's "
        "2000. OPEN: 1990 to 1995 were not found."
    )
    HISTORY_NOTES[f"OECD_{_part}_BALANCE_IDN"] = (
        "Starts 2004, the OECD's first year. The IMF has older quarters, but 17 shared quarters "
        "differ, so they were not joined."
    )
    HISTORY_NOTES[f"OECD_{_part}_BALANCE_SAU"] = (
        "Starts 2006, the OECD's first year. OPEN: no older quarterly figures were found."
    )
    HISTORY_NOTES[f"OECD_{_part}_BALANCE_ARG"] = (
        "Before 2006 from the IMF, equal to the OECD's in all 82 shared quarters."
    )
HISTORY_NOTES["OECD_M3_HUN"] = "Starts December 1990, the OECD's first month. OPEN: no reason read."
HISTORY_NOTES["OECD_IP_CHL"] = "Starts April 1991, the OECD's first month. OPEN: no reason read."
HISTORY_NOTES["OECD_GOODS_BALANCE_ISR"] = (
    "Before 1995 from the IMF, equal to the OECD's in the first 60 shared quarters."
)

# Gaps filled from the staged sources on 30 Dec 2026.
for _iso3 in ("ARM", "AZE", "BLR", "GHA", "MDA"):
    MATCHES[f"IMF_POLICY_{_iso3}"] = _close("As the IMF reports it from the central bank.")
_NO_VALUE = "the BIS lists no figure and gives no reason"
HISTORY_NOTES.update(
    {
        "INDEC_REAL_GDP": (
            "Starts 2004 Q1, the first quarter on INDEC's 2004 base. Quarters are stated as a "
            "yearly rate. OPEN: accounts on older bases were not compared."
        ),
        "IMF_POLICY_ARM": (
            "Starts December 1999, the first month the IMF holds. OPEN: no reason read."
        ),
        "IMF_POLICY_AZE": (
            "Starts December 1992, the first month the IMF holds; until March 1996 it has one "
            "month in each quarter only, and April 1996 is missing too."
        ),
        "IMF_POLICY_BLR": (
            "Starts January 2000, the first month the IMF holds. OPEN: no reason read."
        ),
        "IMF_POLICY_GHA": (
            "December 2024 to May 2025 are missing at the IMF, and nothing is filled in."
        ),
        "IMF_POLICY_MDA": (
            "Starts January 2000, the first month the IMF holds. May 2024 is missing at the IMF."
        ),
        "IMF_UNE_RUS": "Starts January 2010, the first month the IMF holds. OPEN: no reason read.",
        "BIS_CBTA_ID": (
            "Starts 2001 Q4: the BIS has yearly statements only before. Published a quarter later "
            "than other central banks. Up 13% in 2026 Q2; no cause was read."
        ),
        "BIS_CBTA_KW": (
            "1990 Q3 and Q4 are missing because of the Iraqi invasion. The rise of 68% in 2007 Q1 "
            "matches the central bank's foreign reserves, up 68% in the same quarter."
        ),
        "BIS_DSSNFC_LT": (
            "Starts 2000 Q4. Until 2012 the BIS has the last quarter of each year only. Small "
            "amounts: one company's bond moves the total."
        ),
        "BIS_DSSNFC_LV": (
            "Starts 2005 Q4. Until 2010 the BIS has the last quarter of each year only. Small "
            "amounts: one company's bond moves the total."
        ),
        "BIS_IDS_KE": (
            f"Starts 1997 Q4 with 5 to 10 million dollars. From 1998 Q4 to 2014 Q1 {_NO_VALUE}. "
            "Use it from 2014 Q2, Kenya's first sovereign bond."
        ),
        "BIS_IDS_LI": f"From 1998 Q2 to 2001 Q4 {_NO_VALUE}.",
        "BIS_IDS_NG": (
            "Starts 1992 Q1. No figure for 2006 Q4, when Nigeria bought back its Brady par bonds; "
            "the total falls from 1,450 to 175 million dollars across it."
        ),
        "BIS_IDS_OM": f"For 1990 Q4 and from 2002 Q1 to 2004 Q1 {_NO_VALUE}.",
    }
)
_RUSSIA = (
    "The BIS stopped receiving data from Russia's public authorities after 28 February 2022 and "
    "uses public or commercial sources since. Read later figures with caution."
)
for _measure, _from in {
    "CBPOL": "Starts January 1992, the first month the BIS holds.",
    "NEER": "Starts January 1994, the first month the BIS holds.",
    "REER": "Starts January 1994, the first month the BIS holds.",
    "CREDIT": "Starts 1995 Q2, the first quarter the BIS holds.",
    "CREDGAP": "Starts 2005 Q2: the trend needs ten years of credit data.",
    "TCHH": "Starts 1998 Q1, the first quarter the BIS holds.",
    "DSRP": "Starts 1999 Q1, the first quarter the BIS holds.",
    "IDS": "",
}.items():
    HISTORY_NOTES[f"BIS_{_measure}_RU"] = f"{_from} {_RUSSIA}".strip()
HISTORY_NOTES["SSB_GOODS_BALANCE"] = (
    "In kroner and not seasonally adjusted. Imports count freight and insurance (CIF). The large "
    "swings since 2021 follow oil and gas exports in the same table."
)
HISTORY_NOTES["SSB_M3_SA"] = (
    "Starts December 1992: read 30 Dec 2026, no seasonally adjusted money figure for Norway begins "
    "earlier. The unadjusted series it replaced holds 1990 to 1992 and is kept as retired."
)
HISTORY_NOTES["OECD_M3_ZAF"] = (
    "Not seasonally adjusted. The OECD's adjusted copy is not used: from 2004 to 2007 it swings "
    "more than the unadjusted figures, by up to 4 points of yearly growth, and no cause was found."
)
MATCHES |= {
    i: _close("Broad money M3; the US series is M2.")
    for i in ("RBA_M3_SA", "BOJ_M3_SA", "SSB_M3_SA")
}

# Labour cost of the whole economy, 31 Dec 2026: what differs from the business series beside it,
# and the cause of the largest moves that the business series does not share.
_WHOLE_LABOUR_COST = (
    "Covers the whole economy, public administration, schools and hospitals included; the business "
    "labour cost index leaves them out, so the two can differ. "
)
_WHOLE_LABOUR_COST_NOTES = {
    "AT": "Starts in 2009, because Austria has no figures for public services before then.",
    "FR": "Starts in 2008; the business index starts in 1998.",
    "EL": (
        "Starts in 2009. Eurostat has 2000 to 2008, but the index falls 7.3% in 2007 Q4, rises "
        "7.3% in 2008 Q1 and falls 8.2% in 2008 Q4, mostly in education, and no reason is given, "
        "so those years are left out."
    ),
    "HU": (
        "Rises 8.6% in 2022 Q1 and 9.0% in 2026 Q1 and falls back after each: soldiers and police "
        "got a bonus of six months' pay. It also rises 8.2% in 2005 Q1, when public workers got "
        "their extra month's pay in January instead of December."
    ),
    "MT": (
        "Rises 6.3% in 2024 Q4, from a rise of 62% in education; teachers got a new pay deal with "
        "arrears in July 2024, the likely cause."
    ),
    "PT": (
        "Falls 7.3% in 2012 Q2, mostly in public services. Holiday bonuses count in this index; "
        "their suspension for public workers that year is the likely cause."
    ),
    "RO": (
        "Rises 13.8% in 2000 Q2, with education up 90%. The producer gives no reason; pay in the "
        "whole economy was rising fast then."
    ),
    "RS": (
        "Rises 10.6% in 2019 Q4: public pay went up 8% to 15% that November. Education rises 46%, "
        "more than the pay rise explains."
    ),
    "SE": "Starts in 2008, when Sweden's index first covers the public sector.",
    "SI": (
        "Rises 12.2% in 2025 Q4 and falls 6.8% after it: a new law made every employer pay a "
        "winter bonus by 18 December 2025."
    ),
}
_REVISED_22_DEC = (
    " Revised by Eurostat on 22 December 2026: a read as of an earlier date returns the figures it "
    "published before, as read on 12 December 2026."
)
_WHOLE_LABOUR_COST_REVISED = {
    "BG": "",  # nothing was revised
    "EE": "",
    "LT": "",
    "MT": _REVISED_22_DEC + " The revision raised the first half of 2026 by 10% to 12%.",
}
HISTORY_NOTES.update(
    {
        f"ESTAT_LABOUR_COST_{HICP_GEO[iso2]}": _WHOLE_LABOUR_COST
        + _WHOLE_LABOUR_COST_NOTES.get(
            HICP_GEO[iso2], "Starts when Eurostat's table does for this economy."
        )
        + _WHOLE_LABOUR_COST_REVISED.get(HICP_GEO[iso2], _REVISED_22_DEC)
        for iso2 in WHOLE_LABOUR_COST_ECONOMIES
    }
)

HISTORY_NOTES["STATMD_CPI"] = (
    "1992 to 1994 are the IMF's figures and 1995 to 1999 are worked out by QuFin from the "
    "national index; the Bureau's own rate begins in January 2000."
)
HISTORY_NOTES["CBN_CPI"] = (
    "Starts January 2003, the first month of the Central Bank's table. OPEN: older figures of "
    "the statistics bureau not searched. June 2025 repeats May's 26.06; the IMF shows 25.29."
)
