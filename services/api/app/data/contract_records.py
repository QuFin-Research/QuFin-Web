"""Registered breaks (rule 42) and remediation records (rule 43), kept as reviewed data.

`register-contract` loads them into `series_breaks` and `remediation_records`, which the health
engine (rule 36) reads. A break is a discontinuity inside a stored series: a table boundary, a
measure change, a rebase or a renamed row. Values are as published; no adjustment is applied
(`adjustment_applied` is `none`) and no break-adjusted view exists yet (rule 42).
"""

from dataclasses import dataclass
from datetime import date

from app.data.au_ids import ABS_SERIES, RBA_SERIES
from app.data.commodity_ids import PRICE_SERIES
from app.data.gap_ids import EARLIER_BASE
from app.data.hk_ids import HK_SERIES
from app.data.imf_outlook_ids import OUTLOOK_BREAKS
from app.data.mof_ids import MOF_SERIES
from app.data.money_archive import OLDER_MONEY
from app.data.oecd_bop_archive import ARCHIVE, IMF_JOINS, IMF_TABLE, JOINS
from app.data.producer_price_archive import JOINS as PPI_JOINS
from app.data.public_finance_notes import BREAK_ROWS
from app.data.se_ids import SE_EARLIER
from app.data.sg_ids import SG_SERIES
from app.data.statcan_ids import BOC_EARLIER, EARLIER
from app.data.trade_volume_archive import OLDER_QUARTERS as OLDER_VOLUMES

REGISTERED_ON = date(2026, 12, 19)
BASE_YEAR = "base year"  # a new index base: no change is calculated across it


@dataclass(frozen=True)
class Break:
    series_id: str
    effective: date
    kind: str
    source: str
    difference: str


@dataclass(frozen=True)
class Remediation:
    id: str
    series: tuple[str, ...]
    done_on: date
    kind: str
    periods: str
    source: str
    note: str


_SC = "Statistics Canada"
# On joining the euro a country's claims in euro, and on the euro area, stop being foreign reserves.
EURO_ENTRY: dict[str, date] = {
    f"IMF_RES_{iso3}": date(year, 1, 1)
    for year, members in {
        1999: ("AUT", "BEL", "FIN", "IRL", "NLD", "PRT"),
        2001: ("GRC",),
        2007: ("SVN",),
        2008: ("CYP", "MLT"),
        2009: ("SVK",),
        2011: ("EST",),
        2014: ("LVA",),
        2015: ("LTU",),
        2023: ("HRV",),
        2026: ("BGR",),
    }.items()
    for iso3 in members
} | {"TRESEGESM052N": date(1999, 1, 1)}  # Spain
# Quarters Eurostat itself marks as a break ("b") in employment and household consumption.
EUROSTAT_FLAGGED: dict[str, tuple[date, ...]] = {
    "ESTAT_EMP_BE": (date(2009, 1, 1),),
    "ESTAT_EMP_BG": (date(2000, 1, 1),),
    "ESTAT_EMP_HR": (date(2012, 1, 1),),
    "ESTAT_EMP_PL": (date(2003, 1, 1), date(2010, 1, 1), date(2019, 1, 1)),
    "ESTAT_EMP_RO": (date(2004, 1, 1),),
    "ESTAT_HHCONS_AT": (date(2022, 1, 1),),
    "ESTAT_HHCONS_BE": (date(2009, 1, 1),),
    "ESTAT_HHCONS_BG": (date(2000, 1, 1),),
    "ESTAT_HHCONS_IT": (date(2010, 1, 1),),
}
BREAKS: tuple[Break, ...] = (
    Break(
        "STATMD_CPI",
        date(1995, 1, 1),
        "source change",
        "National Bureau of Statistics of Moldova, tables PRE012300 and PRE012600; read on "
        "2027-01-01",
        "1992 to 1994 are the IMF's rate. From 1995 to 2013 the IMF's rate and the one worked "
        "out from the Bureau's index differ by 0.24 points at most.",
    ),
    Break(
        "STATMD_CPI",
        date(2000, 1, 1),
        "calculation",
        "National Bureau of Statistics of Moldova, table PRE012600; read on 2027-01-01",
        "1995 to 1999 are worked out by QuFin from the Bureau's index; from 2000 the rate is the "
        "Bureau's own.",
    ),
    Break(
        "STATCAN_GDP_MONTHLY",
        date(1997, 1, 1),
        "table boundary",
        f"{_SC} table 36-10-0390-01 (1997 dollars, to 1996-12) then the current table; read on "
        "2026-12-29",
        "1990 to 1996 are the older table times 1.503303. In 1997 the two are within 0.02% of "
        "each other; over 1998 to 2007 yearly growth differs by 0.3 points on average and "
        "0.9 at most.",
    ),
    Break(
        "STATCAN_CORE_CPI",
        date(1992, 1, 1),
        "table boundary",
        f"{_SC} table 18-10-0014-01 (1992 basket, to 1991-12) then the current table; read on "
        "2026-12-29",
        "1990 and 1991 are the older table times 0.652507. Over 1993 to 1997 yearly growth differs "
        "by 0.12 points on average and 0.55 at most.",
    ),
    Break(
        "STATCAN_RETAIL_VOLUME",
        date(2004, 1, 1),
        "table boundary",
        f"{_SC} table 20-10-0028-01 (1997 dollars, older industry grouping, to 2003-12) then "
        "table 20-10-0078-01; read on 2026-12-29",
        "1992 to 2003 are the older table times 1.335586. The two share only January to March "
        "2004, within 0.9% of each other, so growth could not be compared.",
    ),
    Break(
        "STATCAN_RETAIL_VOLUME",
        date(2017, 1, 1),
        "table boundary",
        f"{_SC} table 20-10-0078-01 (chained volume, to 2016-12) then the current table; read on "
        "2026-12-29",
        "2004 to 2016 are the older table times 1.083388. Over 2018 to 2022 yearly growth differs "
        "by 0.7 points on average and 2.5 at most.",
    ),
    Break(
        "SCB_RETAIL_SALES",
        date(1991, 1, 1),
        "table boundary",
        "Statistics Sweden table TAB929 (older industry grouping, to 1990-12) then TAB3948; read "
        "on 2026-12-29",
        "1990 is the older table times 0.565438. Over 1992 to 2008 yearly growth differs by 0.1 "
        "points on average and 0.4 at most.",
    ),
    Break(
        "BOJ_M3_SA",
        date(2003, 4, 1),
        "table boundary",
        "OECD copy of adjusted M3 (to 2003-03), then the Bank of Japan, database MD02; read "
        "on 2026-12-30",
        "1990 to March 2003 are OECD figures times 0.010053. Over 283 shared months the level "
        "differs by 0.1% on average and 1.1% at most, and yearly growth by 0.1 points on average "
        "and 1.4 at most.",
    ),
    Break(
        "SSB_M3_SA",
        date(2008, 1, 1),
        "table boundary",
        "Statistics Norway table 08180 (its older M2; the OECD's copy of it before 1995-12), then "
        "table 10948; read on 2026-12-30",
        "1992 to 2007 are the older money measure times 0.942819, set over 2008. The two overlap "
        "to March 2015: yearly growth differs by 0.8 points on average and 1.8 at most.",
    ),
    Break(
        "SSB_M3_SA",
        date(2015, 4, 1),
        "method change",
        "Statistics Norway, note on its closed table 08180; read on 2026-12-31",
        "The statistics were rebuilt from April 2015, and the producer calls earlier figures not "
        "comparable. The level falls 4.0% that month.",
    ),
    *(
        Break(
            series_id,
            date(2015, 1, 1),
            "table boundary",
            "World Trade Organization, quarterly volume index (to 2014 Q4), then the Department of "
            "Statistics Malaysia, monthly; read on 2026-12-29",
            f"2005 to 2014 are the WTO's quarterly figures times {factor}, seasonally adjusted, "
            f"each on the quarter's first month. Yearly growth of the two sources differs by "
            f"{usual} points on average and {most} at most.",
        )
        for series_id, factor, usual, most in (
            ("DOSM_EXPORT_VOLUME_SA", 1.150239, 2.0, 8.7),
            ("DOSM_IMPORT_VOLUME_SA", 0.963571, 1.5, 4.3),
        )
    ),
    Break(
        "STATCAN_TRADE_BALANCE",
        date(1997, 1, 1),
        "table boundary",
        f"{_SC} table 12-10-0070-01 (exports less imports, balance of payments basis, to 1996-12) "
        "then the current table; read on 2026-12-30",
        "1990 to 1996 are the older table times 1.004682. In 1997 the two are at most 13 million "
        "dollars a month apart. Over 1998 to 2014 yearly growth of exports differs by 0.2 points "
        "on average and 2.6 at most, and of imports by 0.1 and 3.0.",
    ),
    Break(
        "STATCAN_IP",
        date(1997, 1, 1),
        "table boundary",
        f"{_SC} table 36-10-0393-01 (basic prices, 1997 dollars, to 1996-12) then the current "
        "table; read on 2026-12-29",
        "1990 to 1996 are the older table times 1.388460. In 1997 the two are within 0.4% of each "
        "other; over 1998 to 2007 yearly growth differs by 1.0 point on average and 2.8 at most.",
    ),
    Break(
        "WTO_IMPORT_VOLUME_IDN",
        date(2008, 1, 1),
        "definition change",
        "Statistics Indonesia, foreign trade statistical bulletin (imports), read on 2026-12-29",
        "Goods entering bonded zones count as imports from here (general trade system); before, "
        "they did not. Volumes rise 19% in the quarter.",
    ),
    Break(
        "ESTAT_LCI_SE",
        date(2008, 1, 1),
        "definition change",
        "Eurostat quality report on Sweden's labour cost index (lci_esqrs_se), read on 2026-12-29",
        "Irregular bonuses are included from here, not before, and the classification changes to "
        "NACE Rev. 2. The index falls 7.4% in the quarter.",
    ),
    *(
        Break(
            series_id,
            effective,
            "flagged by the source",
            "Eurostat lc_lci_r2_q, flag b (break in time series), read on 2026-12-29",
            "Eurostat marks a break here and gives no cause in the table.",
        )
        for series_id, effective in (
            ("ESTAT_LCI_HU", date(2019, 1, 1)),
            ("ESTAT_LABOUR_COST_HU", date(2019, 1, 1)),
            ("ESTAT_LCI_RS", date(2018, 1, 1)),
        )
    ),
    Break(
        "ESTAT_LABOUR_COST_DE",
        date(2022, 1, 1),
        "flagged by the source",
        "Eurostat quality report on Germany's labour cost index (lci_esqrs_de), read on 2026-12-30",
        "The main source changes to the new monthly Earnings Survey; Eurostat marks a break here.",
    ),
    Break(
        "ESTAT_LABOUR_COST_HR",
        date(2016, 1, 1),
        "source change",
        "Eurostat quality report on Croatia's labour cost index (lci_esqrs_hr), read on 2026-12-30",
        "Pay and hours come from tax records from here, not from a survey, and irregular "
        "bonuses are included; Croatia calls the series comparable only from here.",
    ),
    Break(
        "ESTAT_LCI_HR",
        date(2016, 1, 1),
        "source change",
        "Eurostat quality report on Croatia's labour cost index (lci_esqrs_hr), read on 2026-12-30",
        "Pay and hours come from tax records from here, not from a survey, and irregular "
        "bonuses are included; Croatia calls the series comparable only from here.",
    ),
    Break(
        "ESTAT_LABOUR_COST_PT",
        date(2008, 1, 1),
        "definition change",
        "Eurostat quality report on Portugal's labour cost index (lci_esqrs_pt), read on "
        "2026-12-30",
        "Statistics Portugal calls the series comparable only from here; earlier years come "
        "from older versions of the index.",
    ),
    Break(
        "ESTAT_LCI_PT",
        date(2008, 1, 1),
        "definition change",
        "Eurostat quality report on Portugal's labour cost index (lci_esqrs_pt), read on "
        "2026-12-30",
        "Statistics Portugal calls the series comparable only from here; earlier years come "
        "from older versions of the index.",
    ),
    Break(
        "ESTAT_LABOUR_COST_RS",
        date(2018, 1, 1),
        "source change",
        "Eurostat quality report on Serbia's labour cost index (lci_esqrs_rs), read on 2026-12-30",
        "Pay and hours come from tax records from here, not from a survey; Eurostat marks a "
        "break here.",
    ),
    *(Break(*row) for row in BREAK_ROWS),
    *(
        Break(f"IMF_{key}_{b.area}", date(b.year, 1, 1), b.kind, b.source, b.what)
        for b in OUTLOOK_BREAKS
        for key in b.keys
    ),
    *(
        Break(
            p.id,
            month,
            "definition change",
            "World Bank, sheet Description of the monthly price workbook, read on 2026-12-26",
            what,
        )
        for p in PRICE_SERIES
        for month, what in p.breaks
        if p.first is None or month > p.first
    ),
    *(
        Break(
            series_id,
            quarter,
            "method change",
            "Eurostat, break flag in the table, read on 2026-12-25",
            "The publisher marks a break in this quarter and does not describe it in the table.",
        )
        for series_id, quarters in EUROSTAT_FLAGGED.items()
        for quarter in quarters
    ),
    *(
        Break(
            f"ESTAT_PPI_{geo}",
            date(2000, 1, 1),
            BASE_YEAR,
            "Eurostat sts_inppd_m, 2010 = 100 to 1999-12 then 2021 = 100, read on 2026-12-25",
            "The new base starts here. The two move together: their ratio changes by no more than "
            "0.3% in the first 24 shared months. No change is calculated across it.",
        )
        for geo in ("AT", "BE", "EL", "IT", "LU", "NL", "SK")
    ),
    *(
        Break(
            series_id,
            joined,
            BASE_YEAR,
            "OECD copy (PIEATI02, 2015 = 100, through FRED) then Eurostat sts_inppd_m, 2021 = 100, "
            "read on 2026-12-25",
            "Eurostat's table starts here. The two move together: their ratio changes by no more "
            "than 0.7% in the first 60 shared months. No change is calculated across it.",
        )
        for series_id, joined in PPI_JOINS.items()
    ),
    Break(
        "ESTAT_PPI_EA21",
        date(2000, 1, 1),
        BASE_YEAR,
        "Eurostat sts_inppd_m, EA20 on 2015 = 100 to 1999-12 then EA21 on 2021 = 100, read on "
        "2026-12-25",
        "A new base and one more member. The two move together: their ratio changes by no more "
        "than 0.4% in the first 60 shared months. No change is calculated across it.",
    ),
    Break(
        "ESTAT_EA_PPI",
        date(2000, 1, 1),
        BASE_YEAR,
        "Eurostat sts_inpp_m, EA19 on 2010 = 100 to 1999-12 then EA21 on 2021 = 100, read on "
        "2026-12-25",
        "A new base and two more members. The two move together: their ratio changes by no more "
        "than 1.0% in the first 60 shared months. No change is calculated across it.",
    ),
    Break(
        "NBS_RETAIL_SALES",
        date(2025, 1, 1),
        "base revision",
        "NBS monthly releases, amounts and growth compared on 2026-12-26",
        "The office lowered its 2024 figures by about 0.9% without publishing them by month: its "
        "2025 growth rates are about one point higher than these amounts give.",
    ),
    *(
        Break(
            "NBS_INDUSTRIAL_OUTPUT_YOY",
            date(year, 1, 1),
            "scope change",
            "NBS China Statistical Yearbook 2012, industry notes, read on 2026-12-26",
            text,
        )
        for year, text in (
            (2007, "State firms with sales of 5 million yuan or less leave the group."),
            (2011, "The sales threshold rises from 5 to 20 million yuan."),
        )
    ),
    Break(
        "OECD_M3_DNK",
        date(2003, 1, 1),
        "method change",
        "OECD money table and its FRED copy, compared on 2026-12-26",
        "Rises 26.8% in the month in both copies. No document stating the cause was found.",
    ),
    Break(
        "OECD_M3_DNK",
        date(2010, 9, 1),
        "method change",
        "OECD money table and its FRED copy, compared on 2026-12-26",
        "Falls 10.5% in the month, 8.8% in the older copy. No document stating the cause "
        "was found.",
    ),
    Break(
        "OECD_M3_SWE",
        date(1999, 1, 1),
        "method change",
        "OECD money table and its FRED copy, compared on 2026-12-26",
        "Rises 19.1% in the month in both copies. No document stating the cause was found.",
    ),
    Break(
        "OECD_M3_MEX",
        date(2000, 12, 1),
        "method change",
        "OECD money table and its FRED copy, compared on 2026-12-26",
        "Rises 17.6% in the month, 14.9% in the older copy. No document stating the cause "
        "was found.",
    ),
    Break(
        "OECD_RETAIL_MEX",
        date(1992, 10, 1),
        "suspect value",
        "OECD table and its FRED copy, compared on 2026-12-26",
        "One month reads 30% above its neighbours in both copies. Kept as published.",
    ),
    Break(
        "IMF_EMPLOYMENT_ZAF",
        date(2008, 1, 1),
        "method change",
        "IMF Labor Statistics, every change scanned on 2026-12-26",
        "Two quarters a year before, every quarter from here, and the level rises 21.7% "
        "from the third quarter of 2007. The two parts are not comparable.",
    ),
    Break(
        "OECD_M3_DNK",
        date(2004, 1, 1),
        "method change",
        "OECD money table, every change scanned on 2026-12-26",
        "Rises 12.0% in the month. No document stating the cause was found.",
    ),
    Break(
        "OECD_M3_DNK",
        date(2011, 1, 1),
        "method change",
        "OECD money table, every change scanned on 2026-12-26",
        "Falls 10.2% in the month. No document stating the cause was found.",
    ),
    Break(
        "OECD_M3_SWE",
        date(1990, 12, 1),
        "suspect value",
        "OECD money table and its FRED copy, compared on 2026-12-26",
        "Rises 12.1% in the month, 5.8% in the older copy. Kept as published.",
    ),
    Break(
        "ESTAT_EMP_RO",
        date(2002, 1, 1),
        "method change",
        "IZA World of Labor, The labour market in Romania (wol.iza.org), search text of 2026-12-25",
        "Employment falls 11.3% in the quarter. IZA puts the 2002 fall mainly down to a change of "
        "method; Eurostat does not flag it.",
    ),
    Break(
        "ESTAT_EMP_MK",
        date(2022, 1, 1),
        "suspect value",
        "Eurostat namq_10_pe, every quarterly change scanned on 2026-12-25",
        "Employment falls 7.0% in the quarter with no flag. The 2021 census found fewer people, "
        "which may be the cause; no source that says so was found.",
    ),
    *(
        Break(
            series_id,
            joined,
            "method change",
            "National Bank of Slovakia, reserves reporting after 1 January 2009 (nbs.sk); the "
            "stored steps, read on 2026-12-25",
            "The country joined the euro: claims in euro and on the euro area no longer count as "
            "reserves. The fall in this month is a change of definition, not a use of reserves.",
        )
        for series_id, joined in EURO_ENTRY.items()
    ),
    Break(
        "RAS.XGOLD.USD",
        date(2014, 1, 1),
        "suspect value",
        "ECB RAS table against the ECB's monthly reserve template, compared on 2026-12-25",
        "In all twelve months of 2013 the table is 18 to 20% below the ECB's own template; from "
        "January 2014 they agree within 0.4%. The rise of 60 billion dollars in that month is the "
        "end of the fault, not a rise in reserves. Kept as published.",
    ),
    Break(
        "BIS_DSSNFC_GR",
        date(2010, 4, 1),
        "method change",
        "ECB securities statistics for Greece (SEC, F33000), compared on 2026-12-25",
        "Falls from 27.5 to 0.07 billion dollars. The ECB's figures drop the same way between May "
        "and June 2010, so the step is the source's; no document stating the cause was found.",
    ),
    *(
        Break(
            series_id,
            joined,
            "table boundary",
            f"{ARCHIVE}, then OECD DF_BOP (BPM6), compared on 2026-12-25",
            f"Older quarters follow the fifth edition of the IMF manual, later ones the sixth. "
            f"Equal in the first {equal} shared quarters.",
        )
        for series_id, (joined, equal) in JOINS.items()
    ),
    *(
        Break(
            series_id,
            joined,
            "table boundary",
            f"{IMF_TABLE}, then OECD DF_BOP, compared on 2026-12-29",
            f"Older quarters come from the IMF. Equal in the first {equal} shared quarters.",
        )
        for series_id, (joined, equal) in IMF_JOINS.items()
    ),
    Break(
        "CSD_BUSINESS_SITUATION",
        date(2012, 1, 1),
        "table boundary",
        "C&SD press releases (info.gov.hk), then table 330-41001, compared on 2026-12-26",
        "Older quarters are the producer's published percentages, better minus worse. The releases "
        "equal the table in the five shared quarters compared, 2012 Q1 to 2013 Q1.",
    ),
    Break(
        "ESTAT_RETAIL_IE",
        date(2005, 2, 1),
        BASE_YEAR,
        "Eurostat sts_trtu_m, 2021 = 100 to 2005-01 then 2015 = 100, read on 2026-12-25",
        "The 2021 base has no values from here to 2020-12, so the 2015 base fills them. It reads "
        "31% higher in the 61 shared months to 2005-01 (ratio 0.760 to 0.762).",
    ),
    Break(
        "ESTAT_RETAIL_IE",
        date(2021, 1, 1),
        BASE_YEAR,
        "Eurostat sts_trtu_m, 2015 = 100 to 2020-12 then 2021 = 100, read on 2026-12-25",
        "The new base also carries revised figures: its ratio to the old one moves from 0.71 to "
        "0.83 in the 36 shared months of 2021 to 2023. No change is calculated across it.",
    ),
    Break(
        "ESTAT_RETAIL_SE",
        date(2023, 1, 1),
        BASE_YEAR,
        "Eurostat sts_trtu_m, 2015 = 100 to 2022-12 then 2021 = 100, read on 2026-12-25",
        "The new base reads 12.7 to 13.7% lower in the 12 shared months of 2023. A change of "
        "units, not a fall in sales; no change is calculated across it.",
    ),
    Break(
        "WALCL",
        date(2002, 12, 18),
        "table boundary",
        "Federal Reserve H.4.1 releases to 2002-12-11, then the Federal Reserve's series in FRED",
        "Equal to FRED's first values in all 28 shared weeks. On 2013-04-18 the Federal Reserve "
        "moved unamortized discounts on its securities into assets and lowered its series by 0.13% "
        "from this week on, not its older releases: a step of about -1,000 (million dollars).",
    ),
    Break(
        "MOF_BOP_TRADE_SA",
        date(1996, 1, 1),
        "method change",
        "Bank of Japan BP01 BPBPAYATSX12 (previous manual) to 1995-12, then the Ministry",
        "Another balance of payments manual and seasonal adjustment. Over the 72 shared months "
        "the mean gap is 21 on a mean of 5,069 (100 million yen); single months differ by 491 on "
        "average and by up to 3,052. Yearly totals are within 9%.",
    ),
    *(
        Break(
            series_id,
            date(2015, 1, 1),
            "table boundary",
            f"Bank of Japan BP01 {code} for 2014, then the Ministry of Finance workbook",
            "Equal in all 47 shared quarters, so there is no step.",
        )
        for series_id, code in (
            ("MOF_IIP_NET", "BPBP6PN9"),
            ("MOF_IIP_ASSETS", "BPBP6PA9"),
            ("MOF_IIP_LIAB", "BPBP6PL9"),
        )
    ),
    Break(
        "OECD_HHCONS_IND",
        date(2011, 4, 1),
        "method change",
        "OECD DF_QNA, adjusted and unadjusted keys compared on 2026-12-24",
        "Up 9.3% in 2011 Q2 and down 6.0% in Q3, also in the unadjusted figures, in the first "
        "quarter of the 2011-12 base; the publisher gives no explanation.",
    ),
    Break(
        "OECD_HHCONS_IND",
        date(2019, 4, 1),
        "suspect value",
        "OECD DF_QNA, adjusted and unadjusted keys compared on 2026-12-24",
        "Up 8.5% in 2019 Q2 and down 6.8% in Q3 only in the adjusted volume; unadjusted growth "
        "was 7.2% on the year against 12.2%. Kept as published, also in the IMF's copy.",
    ),
    Break(
        "OECD_IR3_IND",
        date(2016, 1, 1),
        "suspect value",
        "OECD DF_FINMARK, scanned on 2026-12-24",
        "5.80 and 5.51 percent in January and February 2016 between 7.20 and 7.26 percent; not "
        "confirmed at the Reserve Bank, whose database did not answer. Kept as published.",
    ),
    *(
        Break(
            series_id,
            date(2016, 1, 1),
            "method change",
            "BIS, Credit to the non-financial sector: changes to the data set, December 2026",
            "The BIS uses Indonesia's financial accounts, which cover every lender, from 2016 Q1 "
            f"and adjusts the earlier years to them. {effect}",
        )
        for series_id, effect in (
            ("BIS_CREDIT_ID", "Up 19% before 2016 and by up to 27% since."),
            ("BIS_CREDGAP_ID", "Computed from the revised ratio."),
            ("BIS_TCHH_ID", "2026 Q1 goes from 15.2 to 19.1% of GDP."),
        )
    ),
    Break(
        "BIS_DSSCG_IN",
        date(2015, 4, 1),
        "suspect value",
        "BIS WS_NA_SEC_DSS, scanned on 2026-12-24",
        "Falls 5.8% in rupees in the quarter in which the BIS begins a separate general government "
        "series; no reason is stated. Kept as published.",
    ),
    Break(
        "INEGI_PPI_MANUFACTURING",
        date(1994, 1, 1),
        "table boundary",
        "OECD copy at FRED (MEXPPDMMINMEI), then INEGI 910503, compared on 2026-12-29",
        "No step: INEGI's figures are the OECD's times one fixed number in all 359 shared months.",
    ),
    Break(
        "STATSNZ_EMPLOYMENT",
        date(2016, 4, 1),
        "method change",
        "Stats NZ Household Labour Force Survey, redesigned from the June 2016 quarter",
        "New questions on paid work and self-employment, and the armed forces are counted. The "
        "level rises 2.6% in that quarter; the change is a break, not a movement.",
    ),
    *(
        Break(
            series_id,
            date(2017, 7, 1),
            "method change",
            "Stats NZ Retail Trade Survey, new design from the September 2017 quarter",
            "Tax records replace the survey for all but the largest businesses; no step is seen.",
        )
        for series_id in ("STATSNZ_RETAIL_SALES", "STATSNZ_RETAIL_VOLUME")
    ),
    Break(
        "STATSNZ_RETAIL_SALES",
        date(1995, 7, 1),
        "table boundary",
        "OECD copy (FRED SLRTTO02NZQ189S) to 1995 Q2, then Stats NZ's retail trade file",
        "Equal in every quarter from 1995 Q3 to 2017 Q2, so there is no step.",
    ),
    Break(
        "IMF_BROAD_MONEY_NZL",
        date(2013, 1, 1),
        "table boundary",
        "OECD copy (FRED MABMM301NZM189N) to 2012-12, then the IMF's series",
        "Equal in all 131 shared months, so there is no step.",
    ),
    Break(
        "SINGSTAT_M3",
        date(2021, 7, 1),
        "table boundary",
        "MAS money supply, SingStat table M920281 (to 2021-06) then M701111",
        "From July 2021 only Singapore-dollar business is counted; before, it was mostly so. "
        "Level -2.7% at the join (743,277 to 723,231 million); the change in 2021-07 is a break.",
    ),
    Break(
        "SINGSTAT_BUDGET_BALANCE",
        date(2015, 4, 1),
        "method change",
        "Accountant-General's Department, SingStat table M130621, table note",
        "IMF Government Finance Statistics Manual 2001 before April 2015, the 2014 manual after.",
    ),
    Break(
        "SINGSTAT_JOB_VACANCIES",
        date(2006, 1, 1),
        "coverage change",
        "Ministry of Manpower, SingStat table M184071, table note",
        "Private sector only before 2006; the public sector is included from 2006, on the "
        "method introduced in 2010.",
    ),
    Break(
        "SINGSTAT_HOME_PRICES",
        date(2015, 1, 1),
        "method change",
        "Urban Redevelopment Authority, SingStat table M212261, table note",
        "From 2015 Q1 a stratified hedonic regression with 5-quarter fixed weights.",
    ),
    Break(
        "SINGSTAT_OFFICE_PRICES",
        date(1998, 10, 1),
        "method change",
        "Urban Redevelopment Authority, SingStat table M210641, table note",
        "Fixed weights before 1998 Q4; weights updated every quarter from then.",
    ),
    Break(
        "SINGSTAT_YIELD_2Y",
        date(2000, 1, 1),
        "method change",
        "MAS, SingStat table M700071, row note",
        "Before 2000 the most common closing bid quoted by dealers; after 2000 the average.",
    ),
    Break(
        "SINGSTAT_YIELD_10Y",
        date(2000, 1, 1),
        "method change",
        "MAS, SingStat table M700071, row note",
        "Before 2000 the most common closing bid quoted by dealers; after 2000 the average.",
    ),
    Break(
        "STATCAN_RETAIL_SALES",
        date(2017, 1, 1),
        "table boundary",
        f"{_SC} table 20-10-0008-01 (to 2016-12) then 20-10-0067-01",
        "Level 3.7 to 6.7% higher in the shared years 2017 to 2022; 2017-01 is a break.",
    ),
    Break(
        "STATCAN_BUILDING_PERMITS",
        date(2017, 1, 1),
        "table boundary",
        f"{_SC} table 34-10-0008-01 (to 2016-12) then 34-10-0285-01",
        "Same measure; levels within 8.4% of each other over the 12 shared months of 2017.",
    ),
    Break(
        "STATCAN_BUILDING_PERMITS",
        date(2018, 1, 1),
        "table boundary",
        f"{_SC} table 34-10-0285-01 (to 2017-12) then 34-10-0292-01",
        "Statistics Canada flags a processing change from January 2018.",
    ),
    Break(
        "STATCAN_FACTORY_ORDERS",
        date(1992, 1, 1),
        "table boundary",
        f"{_SC} table 16-10-0077-01 (SIC-80 basis, to 1991-12) then the current table",
        "Levels differ by up to 6.3% where both exist (1992 to 1997).",
    ),
    Break(
        "STATCAN_EI_CLAIMS",
        date(2007, 1, 1),
        "unexplained jump",
        f"{_SC} table 14-10-0005-01; no reason found there or in The Daily on 2026-12-28",
        "Down 23% in December 2006, up 38% in January 2007. Loaded as the owner's exception.",
    ),
    Break(
        "STATCAN_EI_CLAIMS",
        date(2016, 7, 1),
        "programme change",
        f"{_SC}, The Daily, 22 September 2016",
        "About 87,000 one-time automatic renewals in July 2016; not a rise in layoffs.",
    ),
    Break(
        "STATCAN_EI_CLAIMS",
        date(2020, 10, 1),
        "programme suspended",
        f"{_SC} table 14-10-0005-01, note 5",
        "No values March to September 2020; October 2020 is about seven times February 2020.",
    ),
    Break(
        "BSI.M.U2.Y.U.A20.A.1.U2.2240.Z01.E",
        date(2007, 1, 1),
        "reclassification",
        "ECB BSI: stock change against the transactions series (data type 4), read 2026-12-29",
        "Stock moved 54.9 billion euro, transactions 40.0 billion; the rest is not lending.",
    ),
    Break(
        "BSI.M.U2.Y.U.A20.A.1.U2.2240.Z01.E",
        date(2008, 1, 1),
        "reclassification",
        "ECB BSI: stock change against the transactions series (data type 4), read 2026-12-29",
        "Stock moved 70.4 billion euro, transactions 42.6 billion; the rest is not lending.",
    ),
    Break(
        "BSI.M.U2.Y.U.A20.A.1.U2.2240.Z01.E",
        date(2012, 12, 1),
        "reclassification",
        "ECB BSI: stock change against the transactions series (data type 4), read 2026-12-29",
        "Stock moved -89.7 billion euro, transactions -48.0 billion; the rest is not lending.",
    ),
    Break(
        "BSI.M.U2.Y.U.A21.A.1.U2.2250.Z01.E",
        date(2003, 8, 1),
        "reclassification",
        "ECB BSI: stock change against the transactions series (data type 4), read 2026-12-29",
        "Stock moved -12.4 billion euro, transactions 0.6 billion; the rest is not lending.",
    ),
    Break(
        "BSI.M.U2.Y.U.A21.A.1.U2.2250.Z01.E",
        date(2003, 9, 1),
        "reclassification",
        "ECB BSI: stock change against the transactions series (data type 4), read 2026-12-29",
        "Stock moved -11.3 billion euro, transactions 1.4 billion; the rest is not lending.",
    ),
    Break(
        "BSI.M.U2.Y.U.A21.A.1.U2.2250.Z01.E",
        date(2010, 6, 1),
        "reclassification",
        "ECB BSI: stock change against the transactions series (data type 4), read 2026-12-29",
        "Stock moved 22.5 billion euro, transactions 2.0 billion; the rest is not lending.",
    ),
    Break(
        "BSI.M.U2.Y.U.A21.A.1.U2.2250.Z01.E",
        date(2015, 10, 1),
        "reclassification",
        "ECB BSI: stock change against the transactions series (data type 4), read 2026-12-29",
        "Stock moved 11.8 billion euro, transactions 2.4 billion; the rest is not lending.",
    ),
    Break(
        "BSI.M.U2.Y.U.A21.A.1.U2.2250.Z01.E",
        date(2026, 1, 1),
        "reclassification",
        "ECB BSI: stock change against the transactions series (data type 4), read 2026-12-29",
        "Stock moved 13.2 billion euro, transactions 2.3 billion; the rest is not lending.",
    ),
    Break(
        "STATCAN_POPULATION_15",
        date(2001, 1, 1),
        "population rebasing",
        f"{_SC} table 14-10-0287-01, note 14",
        "A slight level shift from December 2000: the 2015 rebasing was carried back only to 2001.",
    ),
    Break(
        "STATCAN_WHOLESALE_SALES",
        date(1993, 1, 1),
        "table boundary",
        f"{_SC} table 20-10-0044-01 (SIC-80 basis, to 1992-12) then the current table",
        "Levels differ by up to 6.2% where both exist (1993 to 2004).",
    ),
    Break(
        "BOC_YIELD_10Y",
        date(2001, 1, 1),
        "table boundary",
        f"{_SC} table 10-10-0139-01 (the Bank of Canada's series, to 2000-12) then Valet",
        "None: equal over 2001 to 2012, no mismatch.",
    ),
    Break(
        "BOC_YIELD_2Y",
        date(2001, 1, 1),
        "table boundary",
        f"{_SC} table 10-10-0139-01 (the Bank of Canada's series, to 2000-12) then Valet",
        "None: equal over 2001 to 2012, no mismatch.",
    ),
    Break(
        "BOC_TBILL_3M",
        date(2001, 1, 1),
        "table boundary",
        f"{_SC} table 10-10-0139-01 (the Bank of Canada's series, to 2000-12) then Valet",
        "None: equal over 2001 to 2012, no mismatch.",
    ),
    Break(
        "RBA_YIELD_2Y",
        date(2013, 9, 2),
        "table boundary",
        "RBA retired history file f02dhist, then the current table F2",
        "Same series id. No value in either file from 2013-05-18 to 2013-09-01.",
    ),
    Break(
        "RBA_YIELD_10Y",
        date(2013, 5, 20),
        "table boundary",
        "RBA retired history file f02dhist, then the current table F2",
        "Same series id; no difference found where the files meet.",
    ),
    Break(
        "RBA_BILL_3M",
        date(2011, 1, 4),
        "table boundary",
        "RBA retired history file f01dhist, then the current table F1",
        "Same series id; no difference found where the files meet.",
    ),
    *(
        Break(
            f"BOE_GLC_NOM_{years}Y",
            date(2026, 12, 18),
            "provider change",
            "Bank of England gilt nominal spot curve: the Bank changes its market data provider "
            "(Bloomberg and Tradeweb to LSEG and Tullett Prebon) from the curve of 18 Dec 2026",
            "The Bank states the curves stay broadly comparable (0.5 to 2 basis points on "
            "average).",
        )
        for years in (2, 10)
    ),
    *(
        Break(
            f"SNB_YIELD_{years}Y",
            date(2025, 8, 1),
            "measure change",
            "Swiss National Bank spot rates on Confederation bonds: the 2002 method to July 2025, "
            "then a new method",
            "One table from the Bank holds both; it equals the closed table in every month to "
            "July 2025.",
        )
        for years in (2, 10)
    ),
    Break(
        "ABS_TRIMMED_MEAN",
        date(2025, 4, 1),
        "measure change",
        "ABS quarterly CPI (to 2025-03), then the complete monthly CPI",
        "Annual percentage change in both; the monthly series is a complete collection.",
    ),
    Break(
        "ABS_SERVICES_CPI",
        date(2018, 9, 1),
        "measure change",
        "ABS quarterly CPI (to 2018-08), then the retired monthly CPI (CPI_M)",
        "Services CPI, annual percentage change; the monthly series is a partial collection.",
    ),
    Break(
        "ABS_SERVICES_CPI",
        date(2025, 4, 1),
        "measure change",
        "ABS retired monthly CPI (to 2025-03), then the complete monthly CPI",
        "The retired collection was partial; the complete one differs by 0.3 to 0.7 point.",
    ),
    Break(
        "ABS_GFS_GROSS_DEBT",
        date(2020, 7, 1),
        "measure change",
        "ABS GFS balance sheet 'Borrowing' (to 2016-17), then the debt matrix line L1 (2020-21)",
        "Same instruments; no year overlaps and 2017-18 to 2019-20 hold no value (assumption).",
    ),
    Break(
        "ABS_GFS_INTEREST_EXPENSE",
        date(2017, 7, 1),
        "renamed row",
        "ABS GFS 'Other interest expenses' (to 2016-17), then 'Interest expenses n.e.c.'",
        "None: equal in all nine overlapping years.",
    ),
)

_CATALOG_UNCHANGED = "No catalog declaration changed; the data path only read more history."
REMEDIATIONS: tuple[Remediation, ...] = (
    Remediation(
        "R2026-12-26-01",
        ("DHHNGSP", "DCOILWTICO", "DCOILBRENTEU"),
        date(2026, 12, 26),
        "withdrawn values kept",
        "1,768 days from 1997-01-22 to 2011-07-12; 686 from 1990-05-24 to 2015-02-04; 882 from "
        "1990-01-12 to 2014-10-14",
        "FRED's own vintage of 15 Sep 2026, checked against the EIA's API",
        "FRED blanked the days on 16 Sep 2026; the EIA still publishes the same values. "
        "No catalog declaration changed.",
    ),
    Remediation(
        "R2026-12-25-02",
        tuple(f"OECD_BOP_{k}_TUR" for k in ("GCRE", "GDEB", "SBAL", "SCRE", "SDEB")),
        date(2026, 12, 25),
        "wrong value removed",
        "1991-10-01",
        "OECD balance of payments (the value is the publisher's own)",
        "The value filed as 1991 Q4 is the whole year 1991; the owner had it removed, and the "
        "loader leaves it out. " + _CATALOG_UNCHANGED,
    ),
    Remediation(
        "R2026-12-25-01",
        (
            "WALCL",
            "ESTAT_RETAIL_SE",
            "MOF_BOP_TRADE_SA",
            "MOF_IIP_NET",
            "MOF_IIP_ASSETS",
            "MOF_IIP_LIAB",
        ),
        date(2026, 12, 25),
        "deeper backfill",
        "WALCL 1996-06-26 to 2002-12-11; Swedish retail 1991-01 to 2022-12; Japan's trade balance "
        "1990-01 to 1995-12; Japan's investment position 2014 Q1 to Q4",
        "Federal Reserve H.4.1 releases; Eurostat sts_trtu_m on 2015 = 100; Bank of Japan BP01",
        "Older data of the same publisher or compiler (rule 40); each join is in the break "
        "register. " + _CATALOG_UNCHANGED,
    ),
    Remediation(
        "R2026-12-19-01",
        (
            "CENSUS_HV_RVR_RATE",
            "CENSUS_HV_HVR_RATE",
            "CENSUS_HV_HOR_RATE",
            "CENSUS_RESSALES_MEDIAN_SOLD",
            "CENSUS_RESSALES_TOTAL_FORSALE",
            "CENSUS_RESSALES_MONSUP_FORSALE",
        ),
        date(2026, 12, 19),
        "deeper backfill",
        "1990-01 to 1991-12",
        "U.S. Census Bureau API (EITS housing vacancy and residential sales)",
        "A hard-coded 1992 start cut the history; the start is now 1990 (rule 33). "
        + _CATALOG_UNCHANGED,
    ),
    Remediation(
        "R2026-12-19-02",
        tuple(
            f"BIS_GLIUSD_{c}"
            for c in ("AR", "BR", "CL", "CN", "ID", "IN", "MX", "MY", "SA", "TR", "ZA")
        ),
        date(2026, 12, 19),
        "reload after a premature load",
        "1999-01 to 1999-10",
        "BIS data portal, dataflow WS_GLI",
        "Loaded before the BIS began its data in 1999; reloaded. " + _CATALOG_UNCHANGED,
    ),
    Remediation(
        "R2026-12-19-03",
        (
            "STATCAN_RETAIL_SALES",
            "STATCAN_BUILDING_PERMITS",
            "STATCAN_FACTORY_ORDERS",
            "STATCAN_WHOLESALE_SALES",
            "BOC_YIELD_10Y",
            "BOC_YIELD_2Y",
            "BOC_TBILL_3M",
        ),
        date(2026, 12, 19),
        "deeper backfill",
        "retail sales 1991-01 to 2016-12; building permits 1990-01 to 2017-12; factory orders "
        "1990-01 to 1991-12; wholesale 1990-01 to 1992-12; yields 1990 to 2000 "
        "(2-year from 1991-10)",
        "Statistics Canada archived tables (see the break register) and table 10-10-0139-01",
        "Older tables of the same producer were read (rule 40); each join is in the break "
        "register. " + _CATALOG_UNCHANGED,
    ),
    Remediation(
        "R2026-12-19-05",
        ("CENSUS_VIP_V_AXXXX", "CENSUS_VIP_P_AXXXX", "CENSUS_VIP_T_A00XX", "CENSUS_VIP_T_ANRXX"),
        date(2026, 12, 19),
        "deeper backfill",
        "1993-01 to 2001-12",
        "U.S. Census Bureau, Value of Construction Put in Place, seasonally adjusted history files",
        "The API starts in 2002; the Bureau's own files go back to 1993 and equal the API over "
        "the 298 shared months (no break). " + _CATALOG_UNCHANGED,
    ),
    Remediation(
        "R2026-12-19-04",
        ("ABS_GFS_NET_LENDING", "ABS_GFS_INTEREST_EXPENSE", "ABS_GFS_GROSS_DEBT"),
        date(2026, 12, 19),
        "deeper backfill",
        "1998-99 to 2010-11 (gross debt to 2016-17)",
        "ABS Government Finance Statistics, annual releases 2007-08 to 2024-25",
        "Every earlier release was read instead of the newest five. " + _CATALOG_UNCHANGED,
    ),
)


def base_year_breaks(series_id: str) -> tuple[date, ...]:
    """The first period of each new base year of a joined index."""
    return tuple(b.effective for b in BREAKS if b.series_id == series_id and b.kind == BASE_YEAR)


def expected_break_series() -> dict[str, str]:
    """Series that the code joins from more than one table or file, so each holds a break:
    {series id: why}. An unregistered one is a defect (rule 42)."""
    joined: dict[str, str] = {}
    for sid in EARLIER:
        joined[sid] = "joined to an archived Statistics Canada table"
    for sid in SE_EARLIER:
        joined[sid] = "joined to an older Statistics Sweden table"
    for sid in OLDER_MONEY:
        joined[sid] = "continued backwards by an older money measure"
    for sid in OLDER_VOLUMES:
        joined[sid] = "continued backwards by the World Trade Organization's quarters"
    joined["WALCL"] = "joined to the Federal Reserve's own weekly releases before 2002-12-18"
    for sid in EARLIER_BASE:
        joined[sid] = "joined to the same table on its previous base year"
    for sid in PPI_JOINS:
        joined[sid] = "joined to the OECD's copy of the same measure"
    for mof in MOF_SERIES:
        if mof.earlier:
            joined[mof.id] = "joined to the Bank of Japan's series of the same measure"
    for sid in BOC_EARLIER:
        joined[sid] = "joined to the Bank of Canada series in Statistics Canada table 10-10-0139-01"
    for abs_ in ABS_SERIES:
        if len(abs_.segments) > 1:
            joined[abs_.id] = "built from more than one ABS table"
        if len(abs_.gfs) > 1:
            joined[abs_.id] = "built from more than one ABS GFS line"
    for rba in RBA_SERIES:
        if rba.history:
            joined[rba.id] = "joined to a retired RBA history file"
    for hk in HK_SERIES:
        if hk.older:
            joined[hk.id] = "joined to the producer's earlier press releases"
    for sg in SG_SERIES:
        if sg.earlier:
            joined[sg.id] = "joined to a discontinued SingStat table"
    joined["ABS_GFS_INTEREST_EXPENSE"] = "an ABS row renamed in 2017-18"
    return joined
