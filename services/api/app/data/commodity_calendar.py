"""When the EIA's gas storage report and oil outlook and the World Bank's prices became public.

The sources serve today's values only, so release days come from each publisher's rule (rule 9).

- Gas storage: the week ending Friday is published the next Thursday at 10:30 ET. The moved dates
  the EIA lists for 2025 to 2027 are in `GAS_MOVED` (https://ir.eia.gov/ngs/schedule.html, read
  26 Dec 2026). In other years a holiday Thursday moves to the next working day, never early.
- Short-Term Energy Outlook: the first Tuesday after the first Thursday of the month, and
  Wednesday when the Monday before is a federal holiday. The rule gives all twelve dates the EIA
  lists for 2027 (https://www.eia.gov/outlooks/steo/release_schedule.php, read 26 Dec 2026). A
  month is published in the outlook of the month after it.
- Pink Sheet: the first days of the next month (2 Dec 2026, next update 5 Jan 2027, on the
  publisher's page). It gives no rule, so the third working day is used: 6 Jan 2027, a day late
  rather than early.
"""

from datetime import date, timedelta

from app.data.cot_calendar import federal_holidays

THURSDAY = 3
_NOON = (12, 0)
_USUAL = (10, 30)
# The usual Thursday -> the day and hour (Eastern) the EIA moved the gas storage report to.
GAS_MOVED: dict[date, tuple[date, tuple[int, int]]] = {
    date(2025, 1, 2): (date(2025, 1, 3), _USUAL),
    date(2025, 1, 9): (date(2025, 1, 8), _NOON),
    date(2025, 6, 19): (date(2025, 6, 18), _NOON),
    date(2025, 11, 13): (date(2025, 11, 14), _USUAL),
    date(2025, 11, 27): (date(2025, 11, 26), _NOON),
    date(2025, 12, 25): (date(2025, 12, 29), _NOON),
    date(2026, 1, 1): (date(2025, 12, 31), _NOON),
    date(2026, 11, 12): (date(2026, 11, 13), _USUAL),
    date(2026, 11, 26): (date(2026, 11, 25), _NOON),
    date(2026, 12, 24): (date(2026, 12, 23), _NOON),
    date(2027, 11, 11): (date(2027, 11, 10), _NOON),
    date(2027, 11, 25): (date(2027, 11, 24), _NOON),
}


def _working(day: date) -> bool:
    return day.weekday() < 5 and day not in federal_holidays(day.year)


def _month_after(period: date) -> date:
    return date(period.year + period.month // 12, period.month % 12 + 1, 1)


def gas_storage_release(week_ending: date) -> date:
    """The day the week ending `week_ending` (a Friday) was published."""
    release = week_ending + timedelta(days=(4 - week_ending.weekday()) % 7 + 6)
    if release in GAS_MOVED:
        return GAS_MOVED[release][0]
    while not _working(release):
        release += timedelta(days=1)
    return release


def gas_storage_hour(release: date) -> tuple[int, int]:
    """The hour and minute, Eastern time, of a gas storage report."""
    return next((hour for day, hour in GAS_MOVED.values() if day == release), _USUAL)


def steo_release(period: date) -> date:
    """The day the outlook that first covers the whole of a month was published."""
    first = _month_after(period)
    tuesday = first + timedelta(days=(THURSDAY - first.weekday()) % 7 + 5)
    monday = tuesday - timedelta(days=1)
    return tuesday + timedelta(days=1) if monday in federal_holidays(monday.year) else tuesday


def pink_sheet_release(period: date) -> date:
    """The third working day of the month after the one the price describes."""
    day = _month_after(period)
    left = 3
    while True:
        left -= _working(day)
        if left == 0:
            return day
        day += timedelta(days=1)
