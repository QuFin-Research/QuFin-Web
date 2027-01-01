"""The clock time of each release, per publisher release, read from the publisher's own schedule.

A publisher releases a given report at the same local clock time on every date it schedules (the
date moves, the minute does not), so a release is stored once as a clock in the publisher's zone
and turned into a UTC moment with `zoneinfo`, which follows every daylight-saving change (rule 9).
The same moment is then shown in any user's zone (`release_times.to_local`).

Keyed by the series' source and the release the source names for it (`MacroSeriesRow.release_name`),
because one agency does not release everything at one time: the BLS releases Job Openings at 10:00
but every other release in this table at 08:30, and the ONS publishes at 09:30 except for market-
sensitive releases at 07:00. A release without an entry has no hour, never a guess (rule 12); it
keeps a date and is asked on the back-off tiers of the refresh.

Each entry names the publisher's page the time was read from and the day it was read:

- BLS (Employment Situation, Consumer Price Index, Producer Price Index, Employment Cost Index,
  Productivity and Costs: 08:30 ET; Job Openings and Labor Turnover: 10:00 ET), the schedule pages
  at https://www.bls.gov/schedule/news_release/, "all times Eastern", read 8 Dec 2026. The iCal
  file is not fetched: the BLS refuses automated requests to it (rule 28).
- BEA (Gross Domestic Product, Personal Income and Outlays: 08:30 ET), https://www.bea.gov/news/
  schedule, read 8 Dec 2026.
- Census Bureau (New Residential Construction 08:30 ET; New Residential Sales and the full
  Manufacturers' Shipments, Inventories and Orders report 10:00 ET), https://www.census.gov/
  economic-indicators/calendar-listview.html, read 8 Dec 2026. The advance durable goods report
  is a different release at 08:30 and is not this one.
- Employment and Training Administration (weekly claims: 08:30 ET on Thursdays),
  https://www.dol.gov/ui/data.pdf news releases, read 8 Dec 2026.
- Federal Reserve Board (G.17: 09:15 ET, the annual revision at noon; H.4.1: 16:30 ET on
  Thursdays), https://www.federalreserve.gov/releases/g17/release_dates.htm and /releases/h41/,
  read 8 Dec 2026. H.6 and G.19 are left out: their calendar times could not be read
  unambiguously.
- European Central Bank (Monetary developments in the euro area: 10:00 CET), https://www.ecb.
  europa.eu/press/calendars/statscal/mfm/html/stprmp.en.html, read 8 Dec 2026.

Added on 9 Dec 2026 after a saved page of a third-party calendar (not a source: rules 4, 7 and 28)
showed these clock times as leads, each then confirmed at the publisher:

- Fed G.19 consumer credit: "For release at 3 p.m. (Eastern Time)" on its release pages.
- Census Bureau foreign trade (FT-900, U.S. International Trade in Goods and Services): 08:30 ET,
  https://www.census.gov/foreign-trade/schedule.html.
- New York Fed Empire State Manufacturing Survey: 08:30 ET, its economic indicators calendar.
- ONS consumer price inflation and the labour market overview: 07:00 UK time, on the ONS release
  pages and its statement that market-sensitive releases go out at 07:00.
- Eurostat first data releases: 11:00 CET, in Eurostat's impartiality protocol
  (https://ec.europa.eu/eurostat/about-us/impartiality-protocol); its calendar is kept in
  Europe/Luxembourg time. Recorded for the releases that protocol covers and the lead showed
  at 11:00: HICP (flash and final), labour market, national accounts, trade in goods and
  short-term business statistics.

Added the same day for releases already held, confirmed at the publisher: ONS UK trade (07:00),
Census manufacturing and trade inventories and sales (10:00 ET), the Philadelphia Fed survey
(08:30 ET, its FAQ), and Eurostat balance of payments and house prices (11:00 CET, the general
rule of its protocol; the release pages give a date only). The hours of reports QuFin does not
hold yet are in `release_clock_reports.py`.

Left out for want of a verified time: the ONS quarterly national accounts bulletin (only the
monthly GDP release was read at the ONS), the University of Michigan surveys (dates only), Fed H.6,
the BIS, the OECD and the IMF.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

from app.data.census_ids import (
    CONSTRUCTION,
    DURABLE,
    M3,
    MTIS,
    NEW_SALES,
    RETAIL,
    VACANCIES,
    WHOLESALE,
)
from app.data.published_calendars import BIS_TITLES

NEW_YORK = "America/New_York"
CHICAGO = "America/Chicago"
FRANKFURT = "Europe/Berlin"  # CET/CEST; the IANA database has no Frankfurt key
LUXEMBOURG = "Europe/Luxembourg"  # the zone Eurostat's release calendar is kept in
LONDON = "Europe/London"
TOKYO = "Asia/Tokyo"
TORONTO = "America/Toronto"
ZURICH = "Europe/Zurich"
STOCKHOLM = "Europe/Stockholm"
SHANGHAI = "Asia/Shanghai"
HONG_KONG = "Asia/Hong_Kong"


@dataclass(frozen=True)
class Clock:
    zone: str  # the publisher's own IANA zone
    hour: int
    minute: int
    publisher: str  # the label shown with the time

    def at(self, day: date) -> datetime:
        """The UTC moment of a release on `day`, following the publisher's daylight saving."""
        return datetime.combine(day, time(self.hour, self.minute), ZoneInfo(self.zone)).astimezone(
            UTC
        )

    @property
    def label(self) -> str:
        return f"{self.publisher} release schedule, {self.hour:02d}:{self.minute:02d}"


def _bls(hour: int, minute: int) -> Clock:
    return Clock(NEW_YORK, hour, minute, "BLS")


_BLS_0830 = _bls(8, 30)
_BEA_0830 = Clock(NEW_YORK, 8, 30, "BEA")
_CENSUS_0830 = Clock(NEW_YORK, 8, 30, "Census Bureau")
_CENSUS_1000 = Clock(NEW_YORK, 10, 0, "Census Bureau")
_EUROSTAT_1100 = Clock(LUXEMBOURG, 11, 0, "Eurostat")

# (source, release name as the source gives it) -> the clock time of that release
CLOCKS: dict[tuple[str, str], Clock] = {
    ("fred", "Employment Situation"): _BLS_0830,
    ("fred", "Consumer Price Index"): _BLS_0830,
    ("fred", "Producer Price Index"): _BLS_0830,
    ("fred", "Employment Cost Index"): _BLS_0830,
    ("fred", "Productivity and Costs"): _BLS_0830,
    ("fred", "Job Openings and Labor Turnover Survey"): _bls(10, 0),
    ("fred", "Gross Domestic Product"): _BEA_0830,
    ("fred", "Personal Income and Outlays"): _BEA_0830,
    ("bea", "U.S. International Transactions and Investment Position"): _BEA_0830,
    ("census", RETAIL): _CENSUS_0830,
    ("census", DURABLE): _CENSUS_0830,
    ("census", M3): _CENSUS_1000,
    ("census", MTIS): _CENSUS_1000,
    ("census", WHOLESALE): _CENSUS_1000,
    ("census", CONSTRUCTION): _CENSUS_1000,
    ("census", NEW_SALES): _CENSUS_1000,
    ("census", VACANCIES): _CENSUS_1000,
    ("fred", "New Residential Construction"): _CENSUS_0830,
    ("fred", "New Residential Sales"): _CENSUS_1000,
    # The advance report, at 08:30, gives the figure first; the full report follows at 10:00.
    ("fred", "Manufacturer's Shipments, Inventories, and Orders (M3) Survey"): _CENSUS_0830,
    ("fred", "Unemployment Insurance Weekly Claims Report"): Clock(
        NEW_YORK, 8, 30, "Employment and Training Administration"
    ),
    ("fred", "G.17 Industrial Production and Capacity Utilization"): Clock(
        NEW_YORK, 9, 15, "Federal Reserve Board"
    ),
    ("fred", "H.4.1 Factors Affecting Reserve Balances"): Clock(
        NEW_YORK, 16, 30, "Federal Reserve Board"
    ),
    ("ecb", "Monetary developments in the euro area"): Clock(
        FRANKFURT, 10, 0, "European Central Bank"
    ),
    ("census_trade", "Census U.S. International Trade in Goods and Services"): _CENSUS_0830,
    # "at 8:30 a.m. ET on Wednesday", its data release calendar
    ("fred", "Chicago Fed National Financial Conditions Index"): Clock(
        NEW_YORK, 8, 30, "Federal Reserve Bank of Chicago"
    ),
    # "Release (9:30 a.m. CT)"
    ("fred", "Texas Manufacturing Outlook Survey"): Clock(
        CHICAGO, 9, 30, "Federal Reserve Bank of Dallas"
    ),
    # "generally at 1:00 p.m."
    ("fred", "H.6 Money Stock Measures"): Clock(NEW_YORK, 13, 0, "Federal Reserve Board"),
    # "published around 10:00 a.m. Tuesday eastern time"
    ("fred", "Gasoline and Diesel Fuel Update"): Clock(NEW_YORK, 10, 0, "EIA"),
    ("fred", "G.19 Consumer Credit"): Clock(NEW_YORK, 15, 0, "Federal Reserve Board"),
    ("fred", "U.S. International Trade in Goods and Services"): _CENSUS_0830,
    ("fred", "Empire State Manufacturing Survey"): Clock(
        NEW_YORK, 8, 30, "Federal Reserve Bank of New York"
    ),
    ("ons", "ONS GDP quarterly national accounts"): Clock(LONDON, 7, 0, "ONS"),
    ("mlit", "MLIT Real Estate Price Index"): Clock(TOKYO, 17, 0, "Ministry of Land"),
    ("estat", "Statistics Bureau Consumer Price Index"): Clock(TOKYO, 8, 30, "Statistics Bureau"),
    **{
        ("statcan", name): Clock(TORONTO, 8, 30, "Statistics Canada")
        for name in (
            "Statistics Canada housing starts",
            "Statistics Canada GDP by industry",
            "Statistics Canada Labour Force Survey",
            "Statistics Canada productivity and unit labour cost",
            "Bank of Canada monetary aggregates (Statistics Canada)",
            "Statistics Canada international merchandise trade",
            "Statistics Canada balance of international payments",
            "Statistics Canada national accounts",
            "Statistics Canada central government operations",
            "Statistics Canada industrial product price index",
            "Statistics Canada wholesale trade",
            "Statistics Canada job vacancies",
            "Statistics Canada Consumer Price Index",
            "Statistics Canada general government debt",
            "Statistics Canada retail trade",
            "Statistics Canada credit liabilities",
            "Statistics Canada building permits",
            "Statistics Canada new housing price index",
            "Statistics Canada building construction price indexes",
            "Statistics Canada raw materials price index",
            "Statistics Canada new motor vehicle sales",
            "Statistics Canada manufacturing",
            "Statistics Canada international investment position",
        )
    },
    **{
        ("fso", name): Clock(ZURICH, 8, 30, "Federal Statistical Office")
        for name in (
            "FSO turnover statistics",
            "FSO job vacancy statistics",
            "FSO employment statistics",
        )
    },
    **{
        ("snb", name): Clock(ZURICH, 9, 0, "Swiss National Bank")
        for name in ("SNB balance of payments", "SNB monetary aggregates", "SNB money market rates")
    },
    # The edition of 1 Dec 2026 is stamped 14:30.
    ("snb", "SNB bond yields"): Clock(ZURICH, 14, 30, "Swiss National Bank"),
    # "available the day after approximately 09.10" (riksbank.se, read 26 Dec 2026): erring late.
    ("riksbank", "Riksbank market rates"): Clock(STOCKHOLM, 9, 30, "Sveriges Riksbank"),
    # Release pages are stamped 10:00 (33 of 36 months read on 26 Dec 2026).
    **{
        ("nbs", name): Clock(SHANGHAI, 10, 0, "National Bureau of Statistics of China")
        for name in ("NBS industrial production", "NBS retail sales")
    },
    **{},
    **{
        ("censtatd", name): Clock(HONG_KONG, 16, 30, "Census and Statistics Department")
        for name in (
            "C&SD gross domestic product",
            "C&SD consumer price indices",
            "C&SD labour force statistics",
            "C&SD retail sales",
        )
    },
    ("hkma", "HKMA interbank interest rates"): Clock(HONG_KONG, 16, 30, "HKMA"),
    ("boc", "Bank of Canada yields"): Clock(TORONTO, 16, 30, "Bank of Canada"),
    ("boj", "BoJ Corporate Goods Price Index"): Clock(TOKYO, 8, 50, "Bank of Japan"),
    ("boj", "BoJ Money Stock"): Clock(TOKYO, 8, 50, "Bank of Japan"),
    ("mof", "MoF JGB interest rates"): Clock(TOKYO, 17, 0, "Ministry of Finance"),
    ("mof", "MoF balance of payments"): Clock(TOKYO, 8, 50, "Ministry of Finance"),
    ("mof", "MoF international investment position"): Clock(TOKYO, 8, 50, "Ministry of Finance"),
    ("boe", "Bank of England Money and Credit"): Clock(LONDON, 9, 30, "Bank of England"),
    ("boe", "Bank of England yield curves"): Clock(LONDON, 12, 0, "Bank of England"),
    # The BIS calendar gives every publication at 10:00 GMT, "no later than" that moment.
    **{("bis", name): Clock("UTC", 10, 0, "BIS") for name in BIS_TITLES.values()},
    ("ons", "ONS Consumer price inflation"): Clock(LONDON, 7, 0, "ONS"),
    ("ons", "ONS Labour market overview"): Clock(LONDON, 7, 0, "ONS"),
    ("ons", "ONS UK trade"): Clock(LONDON, 7, 0, "ONS"),
    ("fred", "Manufacturing and Trade Inventories and Sales"): _CENSUS_1000,
    ("fred", "Manufacturing Business Outlook Survey"): Clock(
        NEW_YORK, 8, 30, "Federal Reserve Bank of Philadelphia"
    ),
    ("eurostat", "Eurostat Balance of payments"): _EUROSTAT_1100,
    ("eurostat", "Eurostat Residential House Price Index"): _EUROSTAT_1100,
    ("ecb", "Eurosystem international reserves"): Clock(FRANKFURT, 12, 0, "European Central Bank"),
    ("ecb", "ECB euro area balance of payments"): Clock(FRANKFURT, 10, 0, "European Central Bank"),
    ("ecb", "HICP (flash estimate, then final)"): _EUROSTAT_1100,
    ("eurostat", "Eurostat HICP"): _EUROSTAT_1100,
    ("eurostat", "Eurostat Labour market"): _EUROSTAT_1100,
    ("eurostat", "Eurostat National accounts"): _EUROSTAT_1100,
    ("eurostat", "Eurostat International trade in goods"): _EUROSTAT_1100,
    ("eurostat", "Eurostat Short-term business statistics"): _EUROSTAT_1100,
    ("eurostat", "Eurostat Industrial producer prices"): _EUROSTAT_1100,
}


def clock_for(source: str, release_name: str | None) -> Clock | None:
    """The clock time of a series' release, or None when none is recorded for it."""
    if not release_name:
        return None
    if clock := CLOCKS.get((source, release_name)):
        return clock
    if source == "eurostat":  # "National accounts: employment" goes out with its report
        return CLOCKS.get((source, release_name.split(":")[0]))
    return None
