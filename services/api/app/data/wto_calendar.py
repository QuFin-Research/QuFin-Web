"""When each WTO value became public (rule 9: derived from the WTO's stated update months).

The API states the months in which each indicator is updated: April, June, September and December
for the quarterly volumes, July for the average tariffs (read 29 Dec 2026). It gives no day, so
each release is dated on the last day of its month, never early. On 29 Dec 2026 the third quarter
of 2026 was already published, which is the December update. The WTO's statistics page shows
other months for its volume leaflet (October, then January 2027); the data's own months are used.
"""

from datetime import date


def volume_release(period: date) -> date:
    """First quarter in June, second in September, third in December, fourth in April."""
    year = period.year
    return {
        1: date(year, 6, 30),
        4: date(year, 9, 30),
        7: date(year, 12, 31),
        10: date(year + 1, 4, 30),
    }[period.month]


def tariff_release(period: date) -> date:
    """31 July of the year after the one the tariff applied in."""
    return date(period.year + 1, 7, 31)
