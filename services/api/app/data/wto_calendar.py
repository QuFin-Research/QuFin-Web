"""When each WTO value became public (rule 9: derived from the WTO's stated update month).

The API states the month in which each indicator is updated: July for the average tariffs (read
29 Dec 2026). It gives no day, so each release is dated on the last day of the month, never early.
"""

from datetime import date


def tariff_release(period: date) -> date:
    """31 July of the year after the one the tariff applied in."""
    return date(period.year + 1, 7, 31)
