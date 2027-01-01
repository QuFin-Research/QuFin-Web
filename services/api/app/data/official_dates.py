"""Release days read by hand from the publisher's own schedule (rules 9 and 12).

For releases whose publisher gives its schedule on a page and whose supplier lists no coming days:
on 31 Dec 2026 FRED gave no day after December for the BLS reports, and QuFin filled the gap with
an estimate (the jobs report on 6 January; the BLS says 8 January). Only days printed on the
publisher's page are here, never a day worked out from a habit. They come before the supplier's
days for the same release. When a list runs out, the day is an estimate again and is shown as one;
`tests/test_official_dates.py` fails before that happens for the US headline releases.
Where a publisher states a rule and its exceptions instead of a list (rule 9), the days here are
that rule written out: H.6 and the gasoline update.

Read on 31 Dec 2026:
- BLS: https://www.bls.gov/schedule/news_release/ (empsit, jolts, cpi, ppi, eci, prod2).
- Census Bureau: https://www.census.gov/economic-indicators/calendar-listview.html.
- Statistics Canada: https://www150.statcan.gc.ca/n1/dai-quo/cal2-eng.htm, which lists two weeks
  (4 to 15 January 2027); its yearly list refused an automated request and was not read.
- Federal Reserve G.17: https://www.federalreserve.gov/releases/g17/release_dates.htm.

Read on 1 Jan 2027:
- Census Bureau calendar (above), for the trade report.
- Chicago Fed: https://www.chicagofed.org/research/data/data-release-calendar.
- Dallas Fed: https://www.dallasfed.org/research/surveys/tmos.
- Federal Reserve H.6: https://www.federalreserve.gov/releases/h6/ ("the fourth Tuesday of every
  month", or the next business day after a federal holiday).
- SingStat: https://www.singstat.gov.sg/data-tools-services/advance-release-calendar (no time of
  day is stated).
- World Bank: https://www.worldbank.org/en/research/commodity-markets (the next Pink Sheet only; no
  time of day is stated).
- EIA: https://www.eia.gov/petroleum/gasdiesel/schedule.php (Tuesday; the Wednesday after the
  Monday holidays it lists).
"""

from datetime import date

# The pages were read on this day and list what comes after it: a release that was due before it
# is not in the lists, so its series must not be given the first day in them.
COVERS_FROM = date(2026, 12, 31)

OFFICIAL_DATES: dict[tuple[str, str], tuple[date, ...]] = {
    # BLS empsit.htm
    ("fred", "Employment Situation"): (
        date(2027, 1, 8),
        date(2027, 2, 5),
        date(2027, 3, 5),
        date(2027, 4, 2),
        date(2027, 5, 7),
        date(2027, 6, 4),
        date(2027, 7, 2),
        date(2027, 8, 6),
        date(2027, 9, 3),
        date(2027, 10, 8),
        date(2027, 11, 5),
        date(2027, 12, 3),
    ),
    # BLS jolts.htm
    ("fred", "Job Openings and Labor Turnover Survey"): (
        date(2027, 1, 5),
        date(2027, 2, 2),
        date(2027, 3, 9),
        date(2027, 3, 30),
        date(2027, 5, 4),
        date(2027, 6, 2),
        date(2027, 6, 29),
        date(2027, 8, 3),
        date(2027, 8, 31),
        date(2027, 10, 5),
        date(2027, 11, 2),
        date(2027, 12, 1),
    ),
    # BLS cpi.htm
    ("fred", "Consumer Price Index"): (
        date(2027, 1, 13),
        date(2027, 2, 11),
        date(2027, 3, 10),
        date(2027, 4, 13),
        date(2027, 5, 12),
        date(2027, 6, 10),
        date(2027, 7, 14),
        date(2027, 8, 11),
        date(2027, 9, 14),
        date(2027, 10, 14),
        date(2027, 11, 10),
        date(2027, 12, 10),
    ),
    # BLS ppi.htm
    ("fred", "Producer Price Index"): (
        date(2027, 1, 14),
        date(2027, 2, 12),
        date(2027, 3, 12),
        date(2027, 4, 14),
        date(2027, 5, 13),
        date(2027, 6, 11),
        date(2027, 7, 15),
        date(2027, 8, 10),
        date(2027, 9, 10),
        date(2027, 10, 15),
        date(2027, 11, 12),
        date(2027, 12, 15),
    ),
    # BLS eci.htm
    ("fred", "Employment Cost Index"): (
        date(2027, 1, 29),
        date(2027, 4, 30),
        date(2027, 7, 30),
        date(2027, 10, 29),
    ),
    # BLS prod2.htm, the first estimates "(P)" only
    ("fred", "Productivity and Costs"): (
        date(2027, 2, 4),
        date(2027, 5, 6),
        date(2027, 8, 5),
        date(2027, 11, 4),
    ),
    # Census
    ("fred", "New Residential Sales"): (
        date(2027, 1, 27),
        date(2027, 2, 24),
        date(2027, 3, 23),
        date(2027, 4, 23),
        date(2027, 5, 25),
        date(2027, 6, 24),
        date(2027, 7, 26),
        date(2027, 8, 24),
        date(2027, 9, 24),
        date(2027, 10, 26),
        date(2027, 11, 24),
        date(2027, 12, 22),
    ),
    # Census, the advance report, which is first
    ("fred", "Manufacturer's Shipments, Inventories, and Orders (M3) Survey"): (
        date(2027, 1, 27),
        date(2027, 2, 25),
        date(2027, 3, 25),
        date(2027, 4, 27),
        date(2027, 5, 27),
        date(2027, 6, 25),
        date(2027, 7, 28),
        date(2027, 8, 25),
        date(2027, 9, 27),
        date(2027, 10, 27),
        date(2027, 11, 24),
        date(2027, 12, 22),
    ),
    # Census
    ("fred", "Manufacturing and Trade Inventories and Sales"): (
        date(2027, 1, 15),
        date(2027, 2, 17),
        date(2027, 3, 16),
        date(2027, 4, 16),
        date(2027, 5, 14),
        date(2027, 6, 16),
        date(2027, 7, 16),
        date(2027, 8, 16),
        date(2027, 9, 16),
        date(2027, 10, 15),
        date(2027, 11, 16),
        date(2027, 12, 15),
    ),
    # The Daily
    ("statcan", "Statistics Canada international merchandise trade"): (date(2027, 1, 7),),
    # The Daily
    ("statcan", "Statistics Canada Labour Force Survey"): (date(2027, 1, 8),),
    # The Daily
    ("statcan", "Statistics Canada wholesale trade"): (date(2027, 1, 14),),
    # The Daily
    ("statcan", "Statistics Canada manufacturing"): (date(2027, 1, 15),),
    # The Daily
    ("statcan", "Statistics Canada building permits"): (date(2027, 1, 15),),
    # Federal Reserve
    ("fred", "G.17 Industrial Production and Capacity Utilization"): (
        date(2027, 1, 15),
        date(2027, 2, 17),
        date(2027, 3, 15),
        date(2027, 4, 15),
        date(2027, 5, 17),
        date(2027, 6, 16),
        date(2027, 7, 16),
        date(2027, 8, 17),
        date(2027, 9, 16),
        date(2027, 10, 18),
        date(2027, 11, 17),
        date(2027, 12, 16),
    ),
    # Census
    ("census_trade", "Census U.S. International Trade in Goods and Services"): (
        date(2027, 1, 7),
        date(2027, 2, 4),
        date(2027, 3, 9),
        date(2027, 4, 6),
        date(2027, 5, 5),
        date(2027, 6, 9),
        date(2027, 7, 7),
        date(2027, 8, 5),
        date(2027, 9, 8),
        date(2027, 10, 6),
        date(2027, 11, 4),
        date(2027, 12, 7),
    ),
    # Census, the same report as FRED files it
    ("fred", "U.S. International Trade in Goods and Services"): (
        date(2027, 1, 7),
        date(2027, 2, 4),
        date(2027, 3, 9),
        date(2027, 4, 6),
        date(2027, 5, 5),
        date(2027, 6, 9),
        date(2027, 7, 7),
        date(2027, 8, 5),
        date(2027, 9, 8),
        date(2027, 10, 6),
        date(2027, 11, 4),
        date(2027, 12, 7),
    ),
    # Chicago Fed
    ("fred", "Chicago Fed National Financial Conditions Index"): (
        date(2027, 1, 6),
        date(2027, 1, 13),
        date(2027, 1, 21),
        date(2027, 1, 27),
        date(2027, 2, 3),
        date(2027, 2, 10),
        date(2027, 2, 18),
        date(2027, 2, 24),
        date(2027, 3, 3),
        date(2027, 3, 10),
        date(2027, 3, 17),
        date(2027, 3, 24),
        date(2027, 3, 31),
        date(2027, 4, 7),
        date(2027, 4, 14),
        date(2027, 4, 21),
        date(2027, 4, 28),
        date(2027, 5, 5),
        date(2027, 5, 12),
        date(2027, 5, 19),
        date(2027, 5, 26),
        date(2027, 6, 3),
        date(2027, 6, 9),
        date(2027, 6, 16),
        date(2027, 6, 23),
        date(2027, 6, 30),
        date(2027, 7, 7),
        date(2027, 7, 14),
        date(2027, 7, 21),
        date(2027, 7, 28),
        date(2027, 8, 4),
        date(2027, 8, 11),
        date(2027, 8, 18),
        date(2027, 8, 25),
        date(2027, 9, 1),
        date(2027, 9, 9),
        date(2027, 9, 15),
        date(2027, 9, 22),
        date(2027, 9, 29),
        date(2027, 10, 6),
        date(2027, 10, 14),
        date(2027, 10, 20),
        date(2027, 10, 27),
        date(2027, 11, 3),
        date(2027, 11, 10),
        date(2027, 11, 17),
        date(2027, 11, 24),
        date(2027, 12, 1),
        date(2027, 12, 8),
        date(2027, 12, 15),
        date(2027, 12, 22),
        date(2027, 12, 29),
    ),
    # Dallas Fed
    ("fred", "Texas Manufacturing Outlook Survey"): (
        date(2027, 1, 25),
        date(2027, 2, 22),
        date(2027, 3, 29),
        date(2027, 4, 26),
        date(2027, 6, 1),
        date(2027, 6, 28),
        date(2027, 7, 26),
        date(2027, 8, 30),
        date(2027, 9, 27),
        date(2027, 10, 25),
        date(2027, 12, 1),
        date(2027, 12, 29),
    ),
    # Federal Reserve H.6: the fourth Tuesday; none of 2027's is a holiday
    ("fred", "H.6 Money Stock Measures"): (
        date(2027, 1, 26),
        date(2027, 2, 23),
        date(2027, 3, 23),
        date(2027, 4, 27),
        date(2027, 5, 25),
        date(2027, 6, 22),
        date(2027, 7, 27),
        date(2027, 8, 24),
        date(2027, 9, 28),
        date(2027, 10, 26),
        date(2027, 11, 23),
        date(2027, 12, 28),
    ),
    # EIA: Tuesdays, Wednesday in a week with a Monday holiday
    ("fred", "Gasoline and Diesel Fuel Update"): (
        date(2027, 1, 5),
        date(2027, 1, 12),
        date(2027, 1, 20),
        date(2027, 1, 26),
        date(2027, 2, 2),
        date(2027, 2, 9),
        date(2027, 2, 17),
        date(2027, 2, 23),
        date(2027, 3, 2),
        date(2027, 3, 9),
        date(2027, 3, 16),
        date(2027, 3, 23),
        date(2027, 3, 30),
        date(2027, 4, 6),
        date(2027, 4, 13),
        date(2027, 4, 20),
        date(2027, 4, 27),
        date(2027, 5, 4),
        date(2027, 5, 11),
        date(2027, 5, 18),
        date(2027, 5, 25),
        date(2027, 6, 2),
        date(2027, 6, 8),
        date(2027, 6, 15),
        date(2027, 6, 22),
        date(2027, 6, 29),
        date(2027, 7, 7),
        date(2027, 7, 13),
        date(2027, 7, 20),
        date(2027, 7, 27),
        date(2027, 8, 3),
        date(2027, 8, 10),
        date(2027, 8, 17),
        date(2027, 8, 24),
        date(2027, 8, 31),
        date(2027, 9, 8),
        date(2027, 9, 14),
        date(2027, 9, 21),
        date(2027, 9, 28),
        date(2027, 10, 5),
        date(2027, 10, 13),
        date(2027, 10, 19),
        date(2027, 10, 26),
        date(2027, 11, 2),
        date(2027, 11, 9),
        date(2027, 11, 16),
        date(2027, 11, 23),
        date(2027, 11, 30),
        date(2027, 12, 7),
        date(2027, 12, 14),
        date(2027, 12, 21),
        date(2027, 12, 28),
    ),
    # World Bank
    ("worldbank", "Commodity Price Data (The Pink Sheet)"): (date(2027, 1, 5),),
    # SingStat's advance release calendar; national accounts by the full estimate, not the advance
    ("singstat", "SingStat consumer price index"): (
        date(2027, 1, 25),
        date(2027, 2, 23),
        date(2027, 3, 23),
        date(2027, 4, 23),
        date(2027, 5, 24),
        date(2027, 6, 23),
        date(2027, 7, 23),
        date(2027, 8, 23),
        date(2027, 9, 23),
        date(2027, 10, 25),
        date(2027, 11, 23),
        date(2027, 12, 23),
    ),
    ("singstat", "SingStat merchandise trade"): (
        date(2027, 1, 18),
        date(2027, 2, 17),
        date(2027, 3, 17),
        date(2027, 4, 16),
        date(2027, 5, 18),
        date(2027, 6, 17),
        date(2027, 7, 16),
        date(2027, 8, 17),
        date(2027, 9, 17),
        date(2027, 10, 18),
        date(2027, 11, 17),
        date(2027, 12, 17),
    ),
    ("singstat", "SingStat retail sales index"): (
        date(2027, 1, 5),
        date(2027, 2, 5),
        date(2027, 3, 5),
        date(2027, 4, 5),
        date(2027, 5, 5),
        date(2027, 6, 7),
        date(2027, 7, 5),
        date(2027, 8, 5),
        date(2027, 9, 6),
        date(2027, 10, 5),
        date(2027, 11, 5),
        date(2027, 12, 6),
    ),
    ("singstat", "EDB index of industrial production (via SingStat)"): (
        date(2027, 1, 26),
        date(2027, 2, 26),
        date(2027, 3, 29),
        date(2027, 4, 26),
        date(2027, 5, 26),
        date(2027, 6, 28),
        date(2027, 7, 26),
        date(2027, 8, 26),
        date(2027, 9, 27),
        date(2027, 10, 26),
        date(2027, 11, 26),
        date(2027, 12, 27),
    ),
    ("singstat", "SingStat national accounts"): (
        date(2027, 2, 25),
        date(2027, 5, 26),
        date(2027, 8, 25),
        date(2027, 11, 25),
    ),
    ("singstat", "SingStat balance of payments"): (
        date(2027, 2, 25),
        date(2027, 5, 26),
        date(2027, 8, 25),
        date(2027, 11, 25),
    ),
    ("singstat", "SingStat international investment position"): (
        date(2027, 3, 31),
        date(2027, 6, 30),
        date(2027, 9, 30),
        date(2027, 12, 31),
    ),
    ("singstat", "URA property price index (via SingStat)"): (
        date(2027, 1, 22),
        date(2027, 4, 23),
        date(2027, 7, 23),
        date(2027, 10, 22),
    ),
}


# Days whose page also names the period they are for. A series takes one only for that period, so a
# table that runs behind, or a quarterly series filed with a monthly report, is not given a day that
# is not its own. Keyed by (source, release, frequency code); the period is its first day.
# Read on 1 Jan 2027:
# - ECB: https://www.ecb.europa.eu/press/calendars/statscal/html/index.en.html.
# - C&SD: the schedule of regular press releases for 2027 (January to April taken), from
#   https://www.censtatd.gov.hk/en/press_release.html. GDP takes the revised figures' day, when its
#   table has been updated before, not the advance estimate's.
# - BCB: https://www.bcb.gov.br/en/statistics/pressreleasesschedule; BoJ: its release schedule;
#   FSO: https://statistik.admin.ch/de/aktuell/agenda; MoF: its balance of payments page; NBS: its
#   2027 release calendar; ONS: its release calendar (to 20 January only); SCB and SSB: their
#   publishing calendars; SingStat: its advance release calendar; SNB: its data portal calendar and
#   time schedule; Statistics Bureau of Japan: the CPI schedule; US Treasury: the monthly
#   statement's
#   "new data expected". SCB's sector accounts take the national accounts' day.
# - DOSM: https://www.dosm.gov.my/portal-main/arc (January to March; no time of day is stated).
OFFICIAL_BY_PERIOD: dict[tuple[str, str, str], dict[date, date]] = {
    ("ecb", "ECB euro area balance of payments", "M"): {
        date(2026, 11, 1): date(2027, 1, 19),
        date(2026, 12, 1): date(2027, 2, 18),
        date(2027, 1, 1): date(2027, 3, 22),
        date(2027, 2, 1): date(2027, 4, 19),
        date(2027, 3, 1): date(2027, 5, 21),
        date(2027, 4, 1): date(2027, 6, 18),
        date(2027, 5, 1): date(2027, 7, 20),
        date(2027, 6, 1): date(2027, 8, 19),
        date(2027, 7, 1): date(2027, 9, 17),
        date(2027, 8, 1): date(2027, 10, 20),
        date(2027, 9, 1): date(2027, 11, 18),
        date(2027, 10, 1): date(2027, 12, 20),
    },
    ("ecb", "Eurosystem international reserves", "M"): {
        date(2026, 12, 1): date(2027, 1, 15),
        date(2027, 1, 1): date(2027, 2, 15),
        date(2027, 2, 1): date(2027, 3, 15),
        date(2027, 3, 1): date(2027, 4, 15),
        date(2027, 4, 1): date(2027, 5, 14),
        date(2027, 5, 1): date(2027, 6, 15),
        date(2027, 6, 1): date(2027, 7, 15),
        date(2027, 7, 1): date(2027, 8, 13),
        date(2027, 8, 1): date(2027, 9, 15),
        date(2027, 9, 1): date(2027, 10, 15),
        date(2027, 10, 1): date(2027, 11, 15),
        date(2027, 11, 1): date(2027, 12, 15),
    },
    ("ecb", "Monetary developments in the euro area", "M"): {
        date(2026, 12, 1): date(2027, 1, 29),
        date(2027, 1, 1): date(2027, 2, 25),
        date(2027, 2, 1): date(2027, 3, 25),
        date(2027, 3, 1): date(2027, 4, 27),
        date(2027, 4, 1): date(2027, 6, 1),
        date(2027, 5, 1): date(2027, 6, 25),
        date(2027, 6, 1): date(2027, 7, 27),
        date(2027, 7, 1): date(2027, 8, 26),
        date(2027, 8, 1): date(2027, 9, 27),
        date(2027, 9, 1): date(2027, 10, 27),
        date(2027, 10, 1): date(2027, 11, 26),
        date(2027, 11, 1): date(2027, 12, 29),
    },
    ("censtatd", "C&SD retail sales", "M"): {
        date(2026, 11, 1): date(2027, 1, 5),
        date(2026, 12, 1): date(2027, 2, 4),
        date(2027, 1, 1): date(2027, 3, 4),
        date(2027, 2, 1): date(2027, 4, 1),
    },
    ("censtatd", "C&SD external merchandise trade index numbers", "M"): {
        date(2026, 11, 1): date(2027, 1, 14),
        date(2026, 12, 1): date(2027, 2, 11),
        date(2027, 1, 1): date(2027, 3, 17),
        date(2027, 2, 1): date(2027, 4, 15),
    },
    ("censtatd", "C&SD labour force statistics", "M"): {
        date(2026, 12, 1): date(2027, 1, 22),
        date(2027, 1, 1): date(2027, 2, 18),
        date(2027, 2, 1): date(2027, 3, 17),
        date(2027, 3, 1): date(2027, 4, 21),
    },
    ("censtatd", "C&SD consumer price indices", "M"): {
        date(2026, 12, 1): date(2027, 1, 22),
        date(2027, 1, 1): date(2027, 2, 25),
        date(2027, 2, 1): date(2027, 3, 24),
        date(2027, 3, 1): date(2027, 4, 21),
    },
    ("censtatd", "C&SD gross domestic product", "Q"): {
        date(2026, 10, 1): date(2027, 2, 24),
    },
    ("censtatd", "C&SD business receipts indices", "Q"): {
        date(2026, 10, 1): date(2027, 3, 11),
    },
    ("censtatd", "C&SD industrial production", "Q"): {
        date(2026, 10, 1): date(2027, 3, 12),
    },
    ("censtatd", "C&SD producer price indices", "Q"): {
        date(2026, 10, 1): date(2027, 3, 12),
    },
    ("censtatd", "C&SD employment and vacancies statistics", "Q"): {
        date(2026, 10, 1): date(2027, 3, 22),
    },
    ("censtatd", "C&SD payroll statistics", "Q"): {
        date(2026, 10, 1): date(2027, 3, 30),
    },
    ("censtatd", "C&SD Quarterly Business Tendency Survey", "Q"): {
        date(2026, 10, 1): date(2027, 1, 22),
        date(2027, 1, 1): date(2027, 1, 22),
        date(2027, 4, 1): date(2027, 4, 21),
    },
    ("datagovmy", "DOSM Consumer Price Index", "M"): {
        date(2026, 12, 1): date(2027, 1, 19),
        date(2027, 1, 1): date(2027, 2, 22),
        date(2027, 2, 1): date(2027, 3, 19),
    },
    ("datagovmy", "DOSM Producer Price Index", "M"): {
        date(2026, 12, 1): date(2027, 1, 28),
        date(2027, 1, 1): date(2027, 2, 26),
        date(2027, 2, 1): date(2027, 3, 29),
    },
    ("datagovmy", "DOSM Industrial Production Index", "M"): {
        date(2026, 11, 1): date(2027, 1, 8),
        date(2026, 12, 1): date(2027, 2, 9),
        date(2027, 1, 1): date(2027, 3, 8),
    },
    ("datagovmy", "DOSM Labour force survey", "M"): {
        date(2026, 11, 1): date(2027, 1, 11),
        date(2026, 12, 1): date(2027, 2, 11),
        date(2027, 1, 1): date(2027, 3, 8),
    },
    ("datagovmy", "DOSM Malaysian Economic Indicators", "M"): {
        date(2026, 11, 1): date(2027, 1, 25),
        date(2026, 12, 1): date(2027, 2, 23),
        date(2027, 1, 1): date(2027, 3, 25),
    },
    ("datagovmy", "DOSM Wholesale and Retail Trade", "M"): {
        date(2026, 11, 1): date(2027, 1, 12),
        date(2026, 12, 1): date(2027, 2, 10),
        date(2027, 1, 1): date(2027, 3, 5),
    },
    ("datagovmy", "DOSM Gross Domestic Product", "Q"): {
        date(2026, 10, 1): date(2027, 2, 12),
    },
    ("datagovmy", "DOSM Quarterly Services Statistics", "Q"): {
        date(2026, 10, 1): date(2027, 2, 10),
    },
    ("bcb", "BCB fiscal statistics", "M"): {
        date(2026, 12, 1): date(2027, 1, 29),
        date(2027, 1, 1): date(2027, 2, 26),
        date(2027, 2, 1): date(2027, 3, 31),
    },
    ("bcb", "BCB monetary and credit statistics", "M"): {
        date(2026, 12, 1): date(2027, 1, 28),
        date(2027, 1, 1): date(2027, 2, 25),
        date(2027, 2, 1): date(2027, 3, 30),
    },
    ("bcb", "Balance of payments (via BCB SGS)", "M"): {
        date(2026, 12, 1): date(2027, 1, 25),
        date(2027, 1, 1): date(2027, 2, 24),
        date(2027, 2, 1): date(2027, 3, 29),
    },
    ("boj_trade", "BoJ Real Exports and Real Imports", "M"): {
        date(2026, 12, 1): date(2027, 1, 22),
    },
    ("dosm", "DOSM External Trade Indices", "M"): {
        date(2026, 12, 1): date(2027, 1, 29),
        date(2027, 1, 1): date(2027, 2, 26),
        date(2027, 2, 1): date(2027, 3, 26),
    },
    ("estat", "Statistics Bureau Consumer Price Index", "M"): {
        date(2026, 12, 1): date(2027, 1, 22),
        date(2027, 1, 1): date(2027, 2, 19),
        date(2027, 2, 1): date(2027, 3, 19),
    },
    ("fso", "FSO turnover statistics", "M"): {
        date(2026, 10, 1): date(2027, 1, 5),
        date(2026, 11, 1): date(2027, 1, 5),
    },
    ("fso", "FSO new registrations of road vehicles", "M"): {
        date(2026, 12, 1): date(2027, 1, 28),
        date(2027, 1, 1): date(2027, 2, 10),
        date(2027, 2, 1): date(2027, 3, 10),
    },
    ("fso", "FSO employment statistics", "Q"): {
        date(2026, 10, 1): date(2027, 2, 25),
    },
    ("fso", "FSO job vacancy statistics", "Q"): {
        date(2026, 10, 1): date(2027, 2, 25),
    },
    ("mof", "MoF balance of payments", "M"): {
        date(2026, 11, 1): date(2027, 1, 12),
        date(2026, 12, 1): date(2027, 2, 8),
        date(2027, 1, 1): date(2027, 3, 8),
        date(2027, 2, 1): date(2027, 4, 8),
        date(2027, 3, 1): date(2027, 5, 13),
    },
    ("nbs", "NBS industrial production", "M"): {
        date(2026, 12, 1): date(2027, 1, 18),
    },
    ("nbs", "NBS retail sales", "M"): {
        date(2026, 12, 1): date(2027, 1, 18),
    },
    ("ons", "ONS Index of Production", "M"): {
        date(2026, 11, 1): date(2027, 1, 15),
    },
    ("ons", "ONS Producer price inflation", "M"): {
        date(2026, 12, 1): date(2027, 1, 20),
    },
    ("scb", "SCB Financial market statistics", "M"): {
        date(2026, 12, 1): date(2027, 1, 29),
        date(2027, 1, 1): date(2027, 2, 25),
        date(2027, 2, 1): date(2027, 3, 25),
    },
    ("scb", "SCB Labour cost index", "Q"): {
        date(2026, 10, 1): date(2027, 3, 10),
    },
    ("scb", "SCB Labour force survey", "M"): {
        date(2026, 12, 1): date(2027, 1, 29),
        date(2027, 1, 1): date(2027, 2, 19),
        date(2027, 2, 1): date(2027, 3, 19),
    },
    ("scb", "SCB New construction of residential buildings", "Q"): {
        date(2026, 10, 1): date(2027, 2, 23),
    },
    ("scb", "SCB New orders and turnover in industry", "M"): {
        date(2026, 11, 1): date(2027, 1, 12),
        date(2026, 12, 1): date(2027, 2, 10),
        date(2027, 1, 1): date(2027, 3, 10),
    },
    ("scb", "SCB Quarterly sector accounts", "Q"): {
        date(2026, 10, 1): date(2027, 2, 26),
    },
    ("scb", "SCB Real estate prices", "Q"): {
        date(2026, 10, 1): date(2027, 1, 28),
    },
    ("scb", "SCB Registered vehicles", "M"): {
        date(2026, 12, 1): date(2027, 1, 5),
        date(2027, 1, 1): date(2027, 2, 2),
        date(2027, 2, 1): date(2027, 3, 2),
    },
    ("scb", "SCB Turnover in the service sector", "M"): {
        date(2026, 12, 1): date(2027, 1, 29),
        date(2027, 1, 1): date(2027, 2, 26),
        date(2027, 2, 1): date(2027, 3, 30),
    },
    ("singstat", "SingStat unit labour cost", "Q"): {
        date(2026, 10, 1): date(2027, 2, 25),
    },
    ("singstat", "Accountant-General government debt (via SingStat)", "Q"): {
        date(2026, 10, 1): date(2027, 2, 25),
    },
    ("snb", "SNB balance of payments", "Q"): {
        date(2026, 10, 1): date(2027, 3, 23),
    },
    ("snb", "SNB bond yields", "M"): {
        date(2026, 12, 1): date(2027, 1, 4),
    },
    ("snb", "SNB money market rates", "M"): {
        date(2026, 12, 1): date(2027, 1, 4),
    },
    ("snb", "SNB monthly bank statistics", "M"): {
        date(2026, 11, 1): date(2027, 1, 21),
    },
    ("ssb", "SSB External trade in goods, volume and price indices", "Q"): {
        date(2026, 10, 1): date(2027, 1, 15),
    },
    ("ssb", "SSB Monetary aggregates", "M"): {
        date(2026, 12, 1): date(2027, 1, 28),
        date(2027, 1, 1): date(2027, 2, 24),
        date(2027, 2, 1): date(2027, 3, 22),
    },
    ("fred", "Monthly Treasury Statement", "M"): {
        date(2026, 12, 1): date(2027, 1, 13),
    },
    (
        "singstat",
        "Accountant-General government finance (via SingStat)",
        "M",
    ): {
        date(2026, 12, 1): date(2027, 1, 29),
        date(2027, 1, 1): date(2027, 2, 26),
        date(2027, 2, 1): date(2027, 3, 31),
    },
    (
        "singstat",
        "MAS money supply (via SingStat)",
        "M",
    ): {
        date(2026, 12, 1): date(2027, 1, 29),
        date(2027, 1, 1): date(2027, 2, 26),
        date(2027, 2, 1): date(2027, 3, 31),
    },
    (
        "singstat",
        "SingStat manufactured products price index",
        "M",
    ): {
        date(2026, 12, 1): date(2027, 1, 29),
        date(2027, 1, 1): date(2027, 2, 26),
        date(2027, 2, 1): date(2027, 3, 29),
    },
}


# Calendars that may move a typed day: the publisher's own, and FRED for the BLS releases, whose own
# calendar refuses automated requests. FRED's days for other publishers can differ from their pages
# (it lists 8 July 2027 for the Chicago Fed index; the Chicago Fed says 7 July), so they only warn.
PUBLISHERS_OWN = frozenset({"bea", "census", "eurostat", "ons"})
BLS_ON_FRED = frozenset(
    {
        "Employment Situation",
        "Job Openings and Labor Turnover Survey",
        "Consumer Price Index",
        "Producer Price Index",
        "Employment Cost Index",
        "Productivity and Costs",
    }
)


def may_move(key: tuple[str, str]) -> bool:
    source, release = key
    return source in PUBLISHERS_OWN or (source == "fred" and release in BLS_ON_FRED)


def rescheduled(
    typed: tuple[date, ...], calendar: list[date]
) -> tuple[tuple[date, ...], dict[date, date], list[date]]:
    """The typed days, moved where the calendar now says otherwise: (days, {new: old}, unlisted).

    A day is moved when the calendar reaches it, does not list it, and lists another close by (less
    than half way to the neighbouring release, three weeks at most). One with no day close by is
    kept and returned in `unlisted`: it may have been put off, which only a notice can tell.
    """
    days, moved, unlisted = list(typed), {}, []
    listed = set(calendar)
    for i, day in enumerate(typed):
        if not listed or day in listed or max(listed) < day:
            continue
        gaps = [abs((day - typed[j]).days) for j in (i - 1, i + 1) if 0 <= j < len(typed)]
        reach = min(min(gaps, default=20) // 2, 21)
        near = [c for c in listed if abs((c - day).days) <= reach and c not in typed]
        if not near:
            unlisted.append(day)
            continue
        days[i] = min(near, key=lambda c: (abs((c - day).days), c))
        moved[days[i]] = day
    return tuple(sorted(days)), moved, unlisted
