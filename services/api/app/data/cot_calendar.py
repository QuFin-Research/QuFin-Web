"""When each CFTC Commitments of Traders report actually became public.

A report holds positions as of a Tuesday (or the Monday, when Tuesday is a holiday) and is
normally released that Friday at 3:30 pm ET. Using a report before it was public is look-ahead,
so the release date must be right, including the weeks it was late:

- Federal holidays: "Federal holidays may delay release by one or two days" (CFTC release
  schedule). Rule: a federal holiday after the as-of date and up to that Friday moves the
  release to the next business day. It reproduces every delayed week in the CFTC's 2026
  schedule and its 2015, 2021 and 2025 holiday notices; where it may be a day late (a Tuesday
  holiday absorbed by a Monday as-of date) it errs late, which never leaks data.
- Documented exceptions (KNOWN_RELEASES), from the CFTC's Historical Special Announcements:
  https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalSpecialAnnouncements/index.htm
- The 2018-19 shutdown: the CFTC published no per-week dates, only the rule "one report on
  Tuesday and another on Friday of each week until the reports are current", starting Friday
  1 February 2019 (press release 7864-19). Those dates are derived from that rule
  (DERIVED_RELEASES) and are not confirmed one by one.

- Twice a week from 16 December 2026 (press release 9336-26): Monday's positions on Wednesday and
  Wednesday's on Friday, at 3:30 pm ET. SEMIWEEKLY_RELEASES is the CFTC's own list of release days
  through 2027 (release schedule page, read 26 Dec 2026); it has no release between 23 and 30
  December 2026. A report counts as public on the first listed day two days or more after its
  date. Before the list runs out, add the next year's.

- Before 2015 (rows from 1990): the CFTC states only how often and how fast it published ("About
  the COT Reports", read 26 Dec 2026): to 1990, on the 11th or 12th of the following month; from
  1990, mid-month and month end, on the sixth business day after the as-of date; from 1992, every
  two weeks, on the third business day; from 2000, weekly. It gives years, not days, so each rule
  is kept to the end of its last possible year, and the weekly dates of October 1992 to 2000 are
  taken as published with the following week's. These dates are derived and err late.
- Traders in Financial Futures: announced in 2010, with the history back to June 2006 published
  only on 3 December 2010, so no earlier report counts as public before that day.

Times of day are not stated for late releases, so a report counts as public only from its
release date's close; point-in-time reads compare dates, never earlier.
"""

from datetime import date, timedelta
from functools import cache


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def _last_weekday(year: int, month: int, weekday: int) -> date:
    last = date(year, month + 1, 1) - timedelta(days=1) if month < 12 else date(year, 12, 31)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def _observed(day: date) -> date:
    if day.weekday() == 5:
        return day - timedelta(days=1)
    if day.weekday() == 6:
        return day + timedelta(days=1)
    return day


@cache
def federal_holidays(year: int) -> frozenset[date]:
    """US federal holidays as observed (5 U.S.C. 6103)."""
    mon, thu = 0, 3
    days = {
        _observed(date(year, 1, 1)),
        _nth_weekday(year, 1, mon, 3),  # Martin Luther King Jr. Day
        _nth_weekday(year, 2, mon, 3),  # Washington's Birthday
        _last_weekday(year, 5, mon),  # Memorial Day
        _observed(date(year, 7, 4)),
        _nth_weekday(year, 9, mon, 1),  # Labor Day
        _nth_weekday(year, 10, mon, 2),  # Columbus Day
        _observed(date(year, 11, 11)),  # Veterans Day
        _nth_weekday(year, 11, thu, 4),  # Thanksgiving
        _observed(date(year, 12, 25)),
    }
    if year >= 2021:
        days.add(_observed(date(year, 6, 19)))  # Juneteenth
    # New Year's Day falling on a Saturday is observed on the previous year's 31 December.
    if date(year + 1, 1, 1).weekday() == 5:
        days.add(date(year, 12, 31))
    return frozenset(days)


def _is_business_day(day: date) -> bool:
    return day.weekday() < 5 and day not in federal_holidays(day.year)


# As-of date -> actual (or CFTC-announced) release date.
KNOWN_RELEASES: dict[date, date] = {
    # New York's markets closed on 11 September 2001; no notice found, so a week is allowed.
    date(2001, 9, 10): date(2001, 9, 21),
    date(2008, 12, 22): date(2008, 12, 29),  # notice of 29 December 2008
    # 2013 shutdown (press release 6745-13): the first report on 25 October, two in the week of
    # 28 October, at least two in the week of 4 November, on schedule by 8 November. The last
    # day of each week is used.
    date(2013, 10, 1): date(2013, 10, 25),
    date(2013, 10, 8): date(2013, 11, 1),
    date(2013, 10, 15): date(2013, 11, 1),
    date(2013, 10, 22): date(2013, 11, 8),
    date(2013, 10, 29): date(2013, 11, 8),
    date(2014, 12, 23): date(2014, 12, 30),  # notice of 19 December 2014
    date(2015, 6, 30): date(2015, 7, 6),  # July 3 holiday; a premature July 3 file was withdrawn
    date(2020, 12, 21): date(2020, 12, 28),  # extra federal holiday on 24 December
    date(2021, 6, 15): date(2021, 6, 21),  # Juneteenth, first observed 18 June 2021
    date(2025, 1, 7): date(2025, 1, 13),  # national day of mourning, 9 January
    # 2023 ION cyber incident: delayed reports, released on the announcement dates.
    date(2023, 1, 31): date(2023, 2, 24),
    date(2023, 2, 7): date(2023, 3, 3),
    date(2023, 2, 14): date(2023, 3, 8),
    date(2023, 2, 21): date(2023, 3, 10),
    date(2023, 2, 28): date(2023, 3, 14),
    date(2023, 3, 7): date(2023, 3, 16),
    date(2023, 3, 14): date(2023, 3, 21),
    # 2025 shutdown: CFTC catch-up schedule of 9 December 2025 ("new publish date").
    date(2025, 9, 30): date(2025, 11, 19),
    date(2025, 10, 7): date(2025, 11, 21),
    date(2025, 10, 14): date(2025, 11, 25),
    date(2025, 10, 21): date(2025, 12, 2),
    date(2025, 10, 28): date(2025, 12, 5),
    date(2025, 11, 4): date(2025, 12, 9),
    date(2025, 11, 10): date(2025, 12, 10),
    date(2025, 11, 18): date(2025, 12, 12),
    date(2025, 11, 25): date(2025, 12, 15),
    date(2025, 12, 2): date(2025, 12, 17),
    date(2025, 12, 9): date(2025, 12, 19),
    date(2025, 12, 16): date(2025, 12, 23),
    date(2025, 12, 23): date(2025, 12, 29),
}

# 2018-19 shutdown, derived from the CFTC's catch-up rule (see the module docstring).
_SHUTDOWN_2019_AS_OF = (
    date(2018, 12, 24),
    date(2018, 12, 31),
    date(2019, 1, 8),
    date(2019, 1, 15),
    date(2019, 1, 22),
    date(2019, 1, 29),
    date(2019, 2, 5),
    date(2019, 2, 12),
    date(2019, 2, 19),
    date(2019, 2, 26),
)
_SHUTDOWN_2019_RELEASES = (
    date(2019, 2, 1),
    date(2019, 2, 5),
    date(2019, 2, 8),
    date(2019, 2, 12),
    date(2019, 2, 15),
    date(2019, 2, 19),
    date(2019, 2, 22),
    date(2019, 2, 26),
    date(2019, 3, 1),
    date(2019, 3, 5),
)
DERIVED_RELEASES: dict[date, date] = dict(
    zip(_SHUTDOWN_2019_AS_OF, _SHUTDOWN_2019_RELEASES, strict=True)
)


FIRST_SEMIWEEKLY = date(2026, 12, 14)
_SEMIWEEKLY_DAYS: dict[tuple[int, int], tuple[int, ...]] = {
    (2026, 12): (16, 18, 23, 30),
    (2027, 1): (4, 6, 8, 13, 15, 20, 22, 27, 29),
    (2027, 2): (3, 5, 10, 12, 17, 19, 24, 26),
    (2027, 3): (3, 5, 10, 12, 17, 19, 24, 26, 31),
    (2027, 4): (2, 7, 9, 14, 16, 21, 23, 28, 30),
    (2027, 5): (5, 7, 12, 14, 19, 21, 26, 28),
    (2027, 6): (2, 4, 9, 11, 16, 21, 23, 25, 30),
    (2027, 7): (2, 7, 9, 14, 16, 21, 23, 28, 30),
    (2027, 8): (4, 6, 11, 13, 18, 20, 25, 27),
    (2027, 9): (1, 3, 8, 10, 15, 17, 22, 24, 29),
    (2027, 10): (1, 6, 8, 13, 15, 20, 22, 27, 29),
    (2027, 11): (3, 5, 10, 15, 17, 19, 24, 29),
    (2027, 12): (1, 3, 8, 10, 15, 17, 22, 27, 29),
}
SEMIWEEKLY_RELEASES: tuple[date, ...] = tuple(
    date(year, month, day) for (year, month), days in _SEMIWEEKLY_DAYS.items() for day in days
)


def next_release(after: date) -> date | None:
    """The CFTC's first listed release day later than `after`, or None outside its list."""
    if after < SEMIWEEKLY_RELEASES[0]:
        return None
    return next((day for day in SEMIWEEKLY_RELEASES if day > after), None)


def _semiweekly_release(as_of: date) -> date:
    earliest = as_of + timedelta(days=2)
    listed = next((day for day in SEMIWEEKLY_RELEASES if day >= earliest), None)
    if listed is not None:
        return listed
    while not _is_business_day(earliest):
        earliest += timedelta(days=1)
    return earliest


FIRST_CHECKED_WEEK = date(2015, 1, 1)  # every later delay was read from a CFTC notice
FIRST_WEEKLY_AS_OF = date(1992, 10, 1)
LAST_FORTNIGHTLY_YEAR = 2000
TFF_HISTORY_PUBLISHED = date(2010, 12, 3)
# Weekdays when Washington's federal offices were closed though no holiday fell: Hurricane Isabel
# (18 and 19 September 2003, OPM's status archive), and the national days of mourning for
# Presidents Reagan and Ford. No CFTC notice of the 2003 release was found, so the usual three
# business days are counted without the closed days (23 September), which errs late.
_CLOSED_DAYS = frozenset(
    {date(2003, 9, 18), date(2003, 9, 19), date(2004, 6, 11), date(2007, 1, 2)}
)


def _early_business_day(day: date) -> bool:
    """Before 2015: 24 to 26 December count as closed, since presidents often closed federal
    offices next to Christmas. Where they were open, the date errs late."""
    around_christmas = day.month == 12 and 24 <= day.day <= 26
    return _is_business_day(day) and not around_christmas and day not in _CLOSED_DAYS


def _early_business_days_after(day: date, count: int) -> date:
    while count:
        day += timedelta(days=1)
        count -= _early_business_day(day)
    return day


def _early_release(as_of: date) -> date:
    if as_of.year <= 1990:
        month_after = date(as_of.year + as_of.month // 12, as_of.month % 12 + 1, 11)
        return _early_business_days_after(month_after, 1)
    if as_of < FIRST_WEEKLY_AS_OF:
        return _early_business_days_after(as_of, 6)
    if as_of.year <= LAST_FORTNIGHTLY_YEAR:
        as_of += timedelta(days=7)
    friday = as_of + timedelta(days=(4 - as_of.weekday()) % 7)
    return max(friday, _early_business_days_after(as_of, 3))


def financial_release_date(as_of: date) -> date:
    """The day a Traders in Financial Futures report became public."""
    return max(release_date(as_of), TFF_HISTORY_PUBLISHED)


def release_date(as_of: date) -> date:
    """The day a report with positions as of `as_of` became public."""
    if as_of >= FIRST_SEMIWEEKLY:
        return _semiweekly_release(as_of)
    if as_of in KNOWN_RELEASES:
        return KNOWN_RELEASES[as_of]
    if as_of in DERIVED_RELEASES:
        return DERIVED_RELEASES[as_of]
    if as_of < FIRST_CHECKED_WEEK:
        return _early_release(as_of)
    friday = as_of + timedelta(days=(4 - as_of.weekday()) % 7)
    delayed = any(
        not _is_business_day(as_of + timedelta(days=d))
        and (as_of + timedelta(days=d)).weekday() < 5
        for d in range(1, (friday - as_of).days + 1)
    )
    release = friday
    if delayed:
        release = friday + timedelta(days=1)
        while not _is_business_day(release):
            release += timedelta(days=1)
    return release
