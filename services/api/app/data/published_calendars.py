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
