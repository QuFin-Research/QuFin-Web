"""Clock times of releases QuFin does not hold yet, kept ready for when a series is added (rule 37).

Each row is one report: (publisher, report, IANA zone, "HH:MM", the publisher page the time was
read from, note). A time is recorded only where the publisher itself states it, on 9 Dec 2026,
by reading its schedule, release page or embargo line (rule 12). A third-party calendar page was
the lead for which reports to check, never the evidence. Reports whose hour could not be read at
the publisher are not here:

- US: NFIB (second Tuesday, no hour published), University of Michigan (dates only), Challenger
  (7:30 in early 2026, 5:30 from the summer: not stable), API (approximately 16:30).
- Euro area: S&P Global national and final PMIs (the S&P calendar refuses automated requests,
  rule 28), French industrial production, trade and budget, Istat trade, retail and quarterly
  unemployment, Spanish registered unemployment, Swiss PMI, SECO forecasts and unemployment.
- Asia-Pacific: the RBA decision hour, Japanese household spending, machinery orders and economy
  watchers, Japanese revised industrial production and tertiary activity, China customs trade,
  BusinessNZ, Global Dairy Trade, Westpac NZ, S&P Global Australia and Japan PMIs.

Some hours are general rules the publisher states for all its releases (Destatis 08:00, Eurostat
11:00 CET, Stats NZ 10:45). A few rest on a search extract of the publisher's page and say so in
the note; they are to be re-read when the series is added.
"""

from dataclasses import dataclass

from app.data.release_clocks import Clock

NY = "America/New_York"
BERLIN = "Europe/Berlin"
PARIS = "Europe/Paris"
ROME = "Europe/Rome"
ZURICH = "Europe/Zurich"
LONDON = "Europe/London"
TORONTO = "America/Toronto"
SYDNEY = "Australia/Sydney"
TOKYO = "Asia/Tokyo"
SHANGHAI = "Asia/Shanghai"
AUCKLAND = "Pacific/Auckland"


@dataclass(frozen=True)
class Report:
    publisher: str
    name: str
    zone: str
    at: str  # "HH:MM" in the publisher's zone
    evidence: str
    note: str = ""

    @property
    def key(self) -> str:
        return f"{self.publisher}: {self.name}"

    @property
    def clock(self) -> Clock:
        hour, minute = self.at.split(":")
        return Clock(self.zone, int(hour), int(minute), self.publisher)


def _r(publisher: str, name: str, zone: str, at: str, evidence: str, note: str = "") -> Report:
    return Report(publisher, name, zone, at, evidence, note)


BLS = "https://www.bls.gov/schedule/news_release/"
CENSUS = "https://www.census.gov/economic-indicators/calendar-listview.html"
NAR = "https://www.nar.realtor/newsroom/nar-releases-2026-statistical-news-release-schedule"
EUROSTAT = "https://ec.europa.eu/eurostat/about-us/impartiality-protocol"
DESTATIS = "https://www.destatis.de/DE/Presse/Wochenvorschau/_inhalt.html"
SPGLOBAL = "https://www.pmi.spglobal.com/Public/Release/ReleaseDates"
BOJ = "https://www.boj.or.jp/en/about/calendar/index.htm"
ESRI = "https://www.esri.cao.go.jp/jp/stat/stat-schedule.html"
NBS = "https://www.stats.gov.cn/english/PressRelease/ReleaseCalendar/202512/t20251226_1962154.html"

REPORTS: tuple[Report, ...] = (
    # --- United States -------------------------------------------------------------------
    _r("ADP", "National Employment Report", NY, "08:15", "https://mediacenter.adp.com/"),
    _r("ADP", "NER Pulse (weekly)", NY, "08:15", "https://mediacenter.adp.com/", "Tuesdays"),
    _r("BLS", "Import and Export Prices", NY, "08:30", BLS),
    _r("Census Bureau", "Advance Monthly Retail Sales", NY, "08:30", CENSUS),
    _r("Census Bureau", "Construction Spending", NY, "10:00", CENSUS),
    _r("Census Bureau", "Monthly Wholesale Trade", NY, "10:00", CENSUS),
    _r("Census Bureau", "Manufacturing and Trade Inventories and Sales", NY, "10:00", CENSUS),
    _r(
        "Philadelphia Fed",
        "Manufacturing Business Outlook Survey",
        NY,
        "08:30",
        "https://www.philadelphiafed.org/surveys-and-data/regional-economic-analysis/mbos-faqs",
        "third Thursday; moved from 10:00 in November 2015",
    ),
    _r(
        "ISM",
        "Manufacturing PMI",
        NY,
        "10:00",
        "https://www.ismworld.org/supply-management-news-and-reports/reports/ism-pmi-reports/",
        "first business day; January is the second",
    ),
    _r(
        "ISM",
        "Services PMI",
        NY,
        "10:00",
        "https://www.ismworld.org/supply-management-news-and-reports/reports/ism-pmi-reports/",
        "third business day; from a search extract of the page",
    ),
    _r("NAR", "Existing Home Sales", NY, "10:00", NAR),
    _r("NAR", "Pending Home Sales", NY, "10:00", NAR),
    _r(
        "NAHB",
        "Housing Market Index",
        NY,
        "10:00",
        "https://www.nahb.org/news-and-economics/housing-economics/indices/"
        "nahb-wells-fargo-housing-market-index-release-dates",
    ),
    _r("S&P Global", "US Flash PMI", NY, "09:45", SPGLOBAL),
    _r("S&P Global", "US Final Manufacturing PMI", NY, "09:45", SPGLOBAL, "first working day"),
    _r(
        "TIPP",
        "RCM/TIPP Economic Optimism",
        NY,
        "10:00",
        "https://tippinsights.com/rcm-tipp-economic-optimism-index-2026-release-schedule/",
        "first Tuesday",
    ),
    _r(
        "Treasury",
        "TIC Long-Term Securities",
        NY,
        "16:00",
        "https://home.treasury.gov/data/treasury-international-capital-tic-system/"
        "tic-press-releases-by-topic",
    ),
    _r(
        "Federal Reserve Board",
        "FOMC Statement",
        NY,
        "14:00",
        "https://www.federalreserve.gov/newsevents/pressreleases/monetary20261028a.htm",
        "the projections come out with the statement at an SEP meeting",
    ),
    # --- Euro area, Germany, France, Italy, Switzerland ---------------------------------
    _r(
        "Eurostat",
        "Balance of payments",
        "Europe/Luxembourg",
        "11:00",
        EUROSTAT,
        "first data releases are at 11 am CET; the release page gives a date only",
    ),
    _r(
        "Eurostat",
        "Residential house price index",
        "Europe/Luxembourg",
        "11:00",
        EUROSTAT,
        "same general rule",
    ),
    _r("Destatis", "Factory orders", BERLIN, "08:00", DESTATIS, "general rule for press releases"),
    _r("Destatis", "Industrial production", BERLIN, "08:00", DESTATIS, "general rule"),
    _r("Destatis", "Foreign trade", BERLIN, "08:00", DESTATIS, "general rule"),
    _r("Destatis", "Consumer prices (final)", BERLIN, "08:00", DESTATIS, "general rule"),
    _r(
        "ZEW",
        "Economic Sentiment",
        BERLIN,
        "11:05",
        "https://www.zew.de/en/zew/news/2026-release-dates-for-zew-indicator-of-economic-sentiment-fixed",
    ),
    _r(
        "ifo",
        "Business Climate",
        BERLIN,
        "10:30",
        "https://www.ifo.de/en/ifo-business-climate-index-germany-november-2026",
        "from a search extract of ifo's release dates; the page did not render",
    ),
    _r(
        "Sentix",
        "Investor Confidence",
        BERLIN,
        "10:30",
        "https://www.sentix.de/",
        "from a search extract; Mondays",
    ),
    _r(
        "S&P Global", "HCOB Eurozone Flash PMI", BERLIN, "10:00", SPGLOBAL, "embargo line, 1000 CET"
    ),
    _r("S&P Global", "HCOB Germany Flash PMI", BERLIN, "09:30", SPGLOBAL, "embargo line, 0930 CET"),
    _r(
        "INSEE",
        "Consumer prices (final)",
        PARIS,
        "08:45",
        "https://www.insee.fr/fr/statistiques/9161375",
    ),
    _r(
        "Istat",
        "Industrial production",
        ROME,
        "10:00",
        "https://www.istat.it/wp-content/uploads/2026/01/Calendario-2026_-EN.pdf",
        "from a search extract of the calendar PDF",
    ),
    _r(
        "Istat",
        "Monthly employment and unemployment",
        ROME,
        "10:00",
        "https://www.istat.it/wp-content/uploads/2026/01/Calendario-2026_-EN.pdf",
        "from a search extract of the calendar PDF",
    ),
    _r("BFS", "Consumer price index", ZURICH, "08:30", "https://www.bfs.admin.ch/"),
    _r(
        "BFS",
        "Producer and import prices",
        ZURICH,
        "08:30",
        "https://www.bfs.admin.ch/news/de/2026-0209",
    ),
    _r("BFS", "Retail trade", ZURICH, "08:30", "https://statistik.admin.ch/de/news/2026-0233"),
    _r(
        "SNB",
        "Monetary policy assessment",
        ZURICH,
        "09:30",
        "https://www.snb.ch/en/services-events/digital-services/event-schedule",
        "press release 09:30, news conference 10:00",
    ),
    _r(
        "SNB",
        "Quarterly Bulletin",
        ZURICH,
        "15:00",
        "https://www.snb.ch/en/services-events/digital-services/event-schedule",
    ),
    _r(
        "SECO",
        "Consumer sentiment",
        ZURICH,
        "09:00",
        "https://www.seco.admin.ch/en/consumer-sentiment",
    ),
    _r(
        "ECB",
        "Monetary policy decision",
        BERLIN,
        "14:15",
        "https://www.ecb.europa.eu/press/pr/date/2022/html/ecb.pr220627~73acedf868.en.html",
        "since July 2022",
    ),
    _r(
        "ECB",
        "Monetary policy statement and press conference",
        BERLIN,
        "14:45",
        "https://www.ecb.europa.eu/press/pr/date/2026/html/ecb.mp261029~9a493adf17.en.html",
    ),
    # --- United Kingdom and Canada -------------------------------------------------------
    _r(
        "ONS",
        "GDP monthly estimate (with industrial and manufacturing production)",
        LONDON,
        "07:00",
        "https://www.ons.gov.uk/releases/gdpmonthlyestimateukseptember2026",
    ),
    _r(
        "ONS",
        "Construction output",
        LONDON,
        "07:00",
        "https://www.ons.gov.uk/releases/constructionoutputingreatbritainjuly2026",
    ),
    _r(
        "ONS",
        "PAYE real time information (HMRC payrolls)",
        LONDON,
        "07:00",
        "https://www.ons.gov.uk/releases/earningsandemploymentfrompayasyouearnrealtimeinformationukaugust2026",
    ),
    _r(
        "ONS",
        "Producer price inflation",
        LONDON,
        "07:00",
        "https://www.ons.gov.uk/releases/producerpriceinflationuknovember2026",
    ),
    _r(
        "ONS",
        "Retail sales",
        LONDON,
        "07:00",
        "https://www.ons.gov.uk/releases/retailsalesgreatbritainnovember2026",
    ),
    _r(
        "ONS",
        "House prices and private rents",
        LONDON,
        "09:30",
        "https://www.ons.gov.uk/releases/privaterentandhousepricesuknovember2026",
        "the standard 09:30, not the market-sensitive 07:00",
    ),
    _r(
        "Bank of England",
        "Bank Rate decision (MPC)",
        LONDON,
        "12:00",
        "https://www.bankofengland.co.uk/events/upcoming-events",
    ),
    _r(
        "S&P Global",
        "UK Flash PMI",
        LONDON,
        "09:30",
        SPGLOBAL,
        "from search snippets of S&P notices",
    ),
    _r(
        "S&P Global",
        "UK Final Manufacturing and Services PMI",
        LONDON,
        "09:30",
        SPGLOBAL,
        "from a search snippet of the S&P release index",
    ),
    _r("S&P Global", "UK Construction PMI", LONDON, "09:30", SPGLOBAL),
    _r(
        "Statistics Canada",
        "The Daily (all releases)",
        TORONTO,
        "08:30",
        "https://www150.statcan.gc.ca/n1/dai-quo/cal1-eng.htm",
        "the schedule sets one time for every Daily release",
    ),
    _r(
        "Bank of Canada",
        "Policy interest rate announcement",
        TORONTO,
        "09:45",
        "https://www.bankofcanada.ca/2025/08/"
        "bank-canada-publishes-2026-schedule-policy-interest-rate-announcements-other-major-publications/",
    ),
    _r(
        "CMHC",
        "Housing starts",
        TORONTO,
        "08:15",
        "https://www.cmhc-schl.gc.ca/media-newsroom/news-releases/2026/"
        "housing-starts-construction-data-october-2026",
    ),
    _r(
        "S&P Global",
        "Canada Manufacturing PMI",
        TORONTO,
        "09:30",
        SPGLOBAL,
        "from search snippets of S&P notices",
    ),
    # --- Japan ---------------------------------------------------------------------------
    _r(
        "Statistics Bureau of Japan",
        "Labour force survey",
        TOKYO,
        "08:30",
        "https://www.stat.go.jp/data/roudou/pdf/kohyo26.pdf",
        "basic tabulation; detailed is 14:00",
    ),
    _r(
        "MHLW",
        "Monthly labour survey",
        TOKYO,
        "08:30",
        "https://www.mhlw.go.jp/toukei/itiran/roudou/monthly/r08/2608p/dl/pdf2608p.pdf",
    ),
    _r(
        "Cabinet Office",
        "GDP quarterly estimates",
        TOKYO,
        "08:50",
        "https://www.esri.cao.go.jp/en/sna/kouhyou/kouhyou_top.html",
    ),
    _r("Cabinet Office", "Consumer confidence survey", TOKYO, "14:00", ESRI),
    _r("Cabinet Office", "Composite indexes (leading indicators)", TOKYO, "14:00", ESRI),
    _r(
        "Ministry of Finance Japan",
        "Balance of payments",
        TOKYO,
        "08:50",
        "https://www.mof.go.jp/english/policy/international_policy/reference/balance_of_payments/"
        "release_date.htm",
    ),
    _r(
        "Ministry of Finance Japan",
        "Business outlook survey",
        TOKYO,
        "08:50",
        "https://www.mof.go.jp/english/pri/reference/schedule.htm",
    ),
    _r(
        "Ministry of Finance Japan",
        "Corporate statistics (capital spending)",
        TOKYO,
        "08:50",
        "https://www.mof.go.jp/pri/reference/ssc/results/release_info.htm",
    ),
    _r("Bank of Japan", "Tankan", TOKYO, "08:50", BOJ),
    _r("Bank of Japan", "Monetary base and money stock", TOKYO, "08:50", BOJ),
    _r("Bank of Japan", "Corporate goods price index", TOKYO, "08:50", BOJ),
    # --- China ---------------------------------------------------------------------------
    _r("NBS China", "CPI and PPI", SHANGHAI, "09:30", NBS),
    _r("NBS China", "Commercial residential building prices", SHANGHAI, "09:30", NBS),
    _r(
        "NBS China",
        "National economic performance",
        SHANGHAI,
        "10:00",
        NBS,
        "industrial production, fixed asset investment, retail sales, unemployment",
    ),
    _r(
        "S&P Global",
        "RatingDog China Manufacturing PMI",
        SHANGHAI,
        "09:45",
        "https://www.pmi.spglobal.com/Public/Home/PressRelease/402fe5cf21e94c2d83e7c7b5cc6fe2ea",
        "embargo line, 0945 CST",
    ),
    # --- Australia and New Zealand -------------------------------------------------------
    _r(
        "ABS",
        "Labour force",
        SYDNEY,
        "11:30",
        "https://www.abs.gov.au/release-calendar/future-releases-calendar/202612/rcc_labour",
        "the page says all times are 11:30am Canberra time",
    ),
    _r(
        "RBA",
        "Index of commodity prices",
        SYDNEY,
        "16:30",
        "https://www.rba.gov.au/statistics/frequency/",
    ),
    _r(
        "NAB",
        "Monthly business survey",
        SYDNEY,
        "11:30",
        "https://news.nab.com.au/content/dam/nab-news/documents/economics/"
        "nab-monthly-business-survey-may-26.pdf",
        "embargo line",
    ),
    _r(
        "Melbourne Institute",
        "Westpac consumer sentiment",
        SYDNEY,
        "10:30",
        "https://melbourneinstitute.unimelb.edu.au/__data/assets/pdf_file/0008/5663303/"
        "PressReleaseCSI20261110.pdf",
        "embargo line",
    ),
    _r(
        "Melbourne Institute",
        "Inflation expectations",
        SYDNEY,
        "11:00",
        "https://melbourneinstitute.unimelb.edu.au/news/news/macroeconomics/"
        "survey-of-consumer-inflationary-and-wage-expectations",
    ),
    _r(
        "Melbourne Institute",
        "Leading index",
        SYDNEY,
        "11:00",
        "https://melbourneinstitute.unimelb.edu.au/publications/macroeconomic-reports/"
        "latest-news/leading-index",
    ),
    _r(
        "Stats NZ",
        "Gross domestic product",
        AUCKLAND,
        "10:45",
        "https://www.stats.govt.nz/information-releases/gross-domestic-product-june-2026-quarter/",
        "Stats NZ's general rule is 10:45 for its releases",
    ),
    _r(
        "RBNZ",
        "Official Cash Rate decision and Monetary Policy Statement",
        AUCKLAND,
        "14:00",
        "https://www.rbnz.govt.nz/monetary-policy/about-monetary-policy/the-official-cash-rate",
    ),
    _r(
        "ANZ New Zealand",
        "Commodity price index",
        AUCKLAND,
        "13:00",
        "https://www.anz.co.nz/content/dam/anzconz/documents/economics-and-market-research/"
        "2026/ANZ-CPI-20261005.pdf",
    ),
)

REPORT_CLOCKS: dict[str, Clock] = {r.key: r.clock for r in REPORTS}


def report_clock(publisher: str, name: str) -> Clock | None:
    """The clock time of a report by publisher and report name, for a series being added."""
    return REPORT_CLOCKS.get(f"{publisher}: {name}")
