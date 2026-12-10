"""Which of our releases each entry of a supplier's own calendar is (rule 9).

Eurostat's euro indicators calendar (https://ec.europa.eu/eurostat/news/euro-indicators/
release-calendar, read as its iCal feed on 9 Dec 2026) names a release by title, not by dataset.
Each title below is the release that publishes the data of the series filed under our release
name. Only titles that clearly are one of our releases are mapped. The calendar does not list
industrial production, unemployment, retail trade or trade in goods among these euro indicators
(it was read in full), so those releases keep a date estimated from the usual lag until a supplier
calendar for them is read.
"""

# Eurostat calendar title -> (our source, our release name) it dates
EUROSTAT_TITLES: dict[str, tuple[str, str]] = {
    "Inflation (HICP)": ("eurostat", "Eurostat HICP"),
    "Flash estimate inflation euro area": ("ecb", "HICP (flash estimate, then final)"),
    "GDP main aggregates and employment": ("eurostat", "Eurostat National accounts"),
    "Balance of payments": ("eurostat", "Eurostat Balance of payments"),
    "House price index": ("eurostat", "Eurostat Residential House Price Index"),
}
# The final HICP is a release of the same series as the flash estimate (the figure is revised).
EXTRA_KEYS: dict[str, tuple[str, str]] = {
    "Inflation (HICP)": ("ecb", "HICP (flash estimate, then final)"),
}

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
