"""Which of our releases each entry of a supplier's own calendar is (rule 9).

Eurostat's release calendar (https://ec.europa.eu/eurostat/news/release-calendar, read as its iCal
feed) names a release by title, not by dataset. Each title below is the release that publishes the
data of the series filed under our release name. Only titles that clearly are one of our releases
are mapped. Until 1 Jan 2027 only the euro indicators part of the feed was read, which left
industrial production, unemployment, retail trade, trade in goods and government finance on dates
estimated from the usual lag; the whole feed lists them.
"""

import re

_HICP_ECB = ("ecb", "HICP (flash estimate, then final)")
_FINANCE = ("eurostat", "Eurostat Quarterly government finance")
_DEBT = ("eurostat", "Eurostat Quarterly government debt")

# Eurostat calendar title -> the (our source, our release name) it dates
EUROSTAT_TITLES: dict[str, tuple[tuple[str, str], ...]] = {
    "Inflation (HICP)": (("eurostat", "Eurostat HICP"), _HICP_ECB),  # the flash, then the final
    "Flash estimate inflation euro area": (_HICP_ECB,),
    "GDP main aggregates and employment": (
        ("eurostat", "Eurostat National accounts"),
        ("eurostat", "Eurostat National accounts: employment"),
    ),
    "Balance of payments": (("eurostat", "Eurostat Balance of payments"),),
    "House price index": (("eurostat", "Eurostat Residential House Price Index"),),
    "Industrial production": (("eurostat", "Eurostat Short-term business statistics"),),
    "Industrial producer prices, domestic market": (
        ("eurostat", "Eurostat Short-term business statistics: producer prices"),
        ("eurostat", "Eurostat Industrial producer prices"),
    ),
    "Retail trade": (("eurostat", "Eurostat Short-term business statistics: retail trade"),),
    "International trade in goods": (("eurostat", "Eurostat International trade in goods"),),
    "Unemployment": (("eurostat", "Eurostat Labour market"),),
    "Job vacancy": (("eurostat", "Eurostat Job vacancy statistics"),),
    "Labour cost index": (("eurostat", "Eurostat Labour cost index"),),
    "Building permits": (
        ("eurostat", "Eurostat Short-term business statistics: building permits"),
    ),
    "First release sector accounts (households and businesses)": (
        ("eurostat", "Eurostat Quarterly sector accounts"),
    ),
    "Labour Force Survey (LFS) quarter": (
        ("eurostat", "Eurostat Labour force survey"),
        ("eurostat", "Eurostat Labour Force Survey"),
    ),
    "Labour productivity": (
        ("eurostat", "Eurostat Labour productivity and unit labour costs"),
        ("eurostat", "Eurostat National accounts: productivity"),
    ),
    "Government deficit": (_FINANCE,),
    "Quarterly government deficit": (_FINANCE,),
    "Government debt": (_DEBT,),
    "Quarterly government debt": (_DEBT,),
}

# The labour force survey is titled by the quarter it covers: "... (LFS) Q1/2027 main indicators".
_LFS_QUARTER = re.compile(r"^Labour Force Survey \(LFS\) Q\d/\d{4}( main indicators| data)?$")


def eurostat_title(title: str) -> str:
    """The calendar's title as `EUROSTAT_TITLES` spells it: the feed carries stray non-breaking
    spaces, and names the labour force survey by its quarter."""
    plain = " ".join(title.replace("\ufffd", " ").split())
    return "Labour Force Survey (LFS) quarter" if _LFS_QUARTER.match(plain) else plain


# BEA's own release-date file (https://apps.bea.gov/API/signup/release_dates.json, read 9 Dec 2026)
# names releases by title. Each title below is the release FRED files our series under, so the
# dates join the ones FRED gives for the same release and reach past FRED's few scheduled days.
# Only entries at 08:30 New York count: the file also lists the same title at 09:00 and 10:00
# (companion tables), which are not the monthly release.
BEA_TITLES: dict[str, tuple[tuple[str, str], ...]] = {
    "Gross Domestic Product": (("fred", "Gross Domestic Product"),),
    "Personal Income and Outlays": (("fred", "Personal Income and Outlays"),),
    "U.S. International Trade in Goods and Services": (
        ("fred", "U.S. International Trade in Goods and Services"),
    ),
    "U.S. International Transactions": (
        ("fred", "U.S. International Transactions"),
        ("bea", "U.S. International Transactions and Investment Position"),
    ),
    "U.S. International Investment Position": (
        ("bea", "U.S. International Transactions and Investment Position"),
    ),
    "U.S. International Transactions and Investment Position": (
        ("fred", "U.S. International Transactions"),
        ("bea", "U.S. International Transactions and Investment Position"),
    ),
}

# The ONS release calendar (https://www.ons.gov.uk/calendar/releasecalendar, an iCalendar file read
# 10 Dec 2026) names releases by title; the "time series" companions and the other releases are
# not ours. Only an event whose status is Confirmed counts: a Provisional date can still move and
# a Postponed one has none (rule 9). (title prefix, our release name), matched without case.
ONS_TITLES: tuple[tuple[str, str], ...] = (
    ("Consumer price inflation, UK:", "ONS Consumer price inflation"),
    ("UK Labour Market:", "ONS Labour market overview"),
    ("UK trade:", "ONS UK trade"),
    ("GDP quarterly national accounts, UK:", "ONS GDP quarterly national accounts"),
)

# The BIS release calendar (https://data.bis.org/feed.xml, read 10 Dec 2026) titles each item
# "<statistic>, <period> / <kind>". Revisions are not the release; the BIS says data come out no
# later than the stated moment, so each day is never early (rule 9).
BIS_TITLES: dict[str, str] = {
    "Central bank policy rates": "BIS Central bank policy rates",
    "Effective exchange rates": "BIS Effective exchange rates",
    "Residential property prices": "BIS Residential property prices",
    "Commercial property prices": "BIS Commercial property prices",
    "Consumer prices": "BIS Consumer prices",
    "Central bank total assets": "BIS Central bank total assets",
    "Credit to the non-financial sector": "BIS Total credit",
    "Credit-to-GDP gaps": "BIS Credit-to-GDP gaps",
    "Debt securities statistics": "BIS Debt securities statistics",
    "Debt service ratios": "BIS Debt service ratios",
    "Global liquidity": "BIS Global liquidity indicators",
    "International debt securities": "BIS International debt securities",
}
