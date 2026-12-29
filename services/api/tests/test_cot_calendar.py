"""CFTC release dates must match what the CFTC published, so backtests never see a report early."""

from datetime import date

import pytest

from app.data.cot_calendar import (
    FIRST_SEMIWEEKLY,
    SEMIWEEKLY_RELEASES,
    federal_holidays,
    financial_release_date,
    next_release,
    release_date,
)

# CFTC 2026 release schedule (cftc.gov, Commitments of Traders release schedule): the weeks
# marked "Delayed release date due to a federal holiday".
DELAYED_2026 = {
    date(2025, 12, 30): date(2026, 1, 5),
    date(2026, 6, 16): date(2026, 6, 22),
    date(2026, 6, 30): date(2026, 7, 6),
    date(2026, 11, 10): date(2026, 11, 16),
    date(2026, 11, 24): date(2026, 11, 30),
}


@pytest.mark.parametrize(("as_of", "released"), DELAYED_2026.items())
def test_holiday_weeks_match_the_cftc_2026_schedule(as_of, released):
    assert release_date(as_of) == released


def test_every_other_week_to_december_2026_is_released_on_friday():
    as_of = date(2026, 1, 6)
    while as_of < FIRST_SEMIWEEKLY:
        if as_of not in DELAYED_2026:
            released = release_date(as_of)
            assert released.weekday() == 4 and (released - as_of).days == 3, as_of
        as_of = date.fromordinal(as_of.toordinal() + 7)


@pytest.mark.parametrize(
    ("as_of", "released"),
    [
        (date(2015, 6, 30), date(2015, 7, 6)),  # July 3 notice
        (date(2021, 6, 15), date(2021, 6, 21)),  # first Juneteenth
        (date(2020, 12, 21), date(2020, 12, 28)),  # extra Christmas Eve holiday
        (date(2025, 1, 7), date(2025, 1, 13)),  # national day of mourning
        (date(2023, 2, 7), date(2023, 3, 3)),  # ION cyber incident
        (date(2025, 9, 30), date(2025, 11, 19)),  # 2025 shutdown catch-up
        (date(2025, 12, 23), date(2025, 12, 29)),  # back on schedule
        (date(2018, 12, 24), date(2019, 2, 1)),  # 2018-19 shutdown, first catch-up release
        (date(2019, 2, 26), date(2019, 3, 5)),  # last catch-up release
        (date(2019, 3, 5), date(2019, 3, 8)),  # current again
    ],
)
def test_documented_late_releases(as_of, released):
    assert release_date(as_of) == released


def test_federal_holidays_include_observed_days():
    h2026 = federal_holidays(2026)
    assert date(2026, 7, 3) in h2026  # July 4 is a Saturday
    assert date(2026, 11, 26) in h2026  # Thanksgiving
    assert date(2020, 6, 19) not in federal_holidays(2020)  # Juneteenth from 2021
    assert date(2021, 12, 31) in federal_holidays(2021)  # New Year 2022 is a Saturday


def test_a_report_is_never_public_before_friday():
    as_of = date(1990, 1, 2)
    while as_of < date(2026, 11, 1):
        assert (release_date(as_of) - as_of).days >= 3
        as_of = date.fromordinal(as_of.toordinal() + 7)


@pytest.mark.parametrize(
    ("as_of", "released"),
    [
        (date(2026, 12, 8), date(2026, 12, 11)),  # the last weekly report
        (date(2026, 12, 14), date(2026, 12, 16)),  # press release 9336-26
        (date(2026, 12, 16), date(2026, 12, 18)),
        (date(2026, 12, 21), date(2026, 12, 23)),  # seen at the CFTC that day
        (date(2026, 12, 23), date(2026, 12, 30)),  # no release listed in between: never early
        (date(2026, 12, 30), date(2027, 1, 4)),  # New Year
        (date(2027, 11, 24), date(2027, 11, 29)),  # Thanksgiving
        (date(2028, 1, 3), date(2028, 1, 5)),  # after the CFTC's list
    ],
)
def test_reports_come_twice_a_week_from_16_december_2026(as_of, released):
    assert release_date(as_of) == released


def test_the_listed_release_days_are_business_days_in_order():
    assert list(SEMIWEEKLY_RELEASES) == sorted(set(SEMIWEEKLY_RELEASES))
    assert all(d.weekday() < 5 and d not in federal_holidays(d.year) for d in SEMIWEEKLY_RELEASES)
    assert next_release(date(2026, 12, 23)) == date(2026, 12, 30)
    assert next_release(date(2026, 12, 11)) is None and next_release(date(2027, 12, 29)) is None


@pytest.mark.parametrize(
    ("as_of", "released"),
    [
        (date(1990, 3, 30), date(1990, 4, 12)),  # the 11th or 12th of the following month
        (date(1991, 3, 15), date(1991, 3, 25)),  # sixth business day
        (date(1995, 8, 1), date(1995, 8, 11)),  # every two weeks: with the next week's report
        (date(2005, 3, 1), date(2005, 3, 4)),
        (date(2003, 9, 16), date(2003, 9, 23)),  # Hurricane Isabel closed offices 18-19 Sept
        (date(2004, 6, 8), date(2004, 6, 14)),  # federal offices closed on Friday 11 June
        (date(2008, 12, 30), date(2009, 1, 5)),  # CFTC notice of 29 December 2008
        (date(2009, 12, 29), date(2010, 1, 4)),  # CFTC notice of 7 January 2010
        (date(2013, 10, 1), date(2013, 10, 25)),  # press release 6745-13
        (date(2014, 12, 23), date(2014, 12, 30)),  # CFTC notice of 19 December 2014
    ],
)
def test_older_releases_follow_the_cftc_record_and_err_late(as_of, released):
    assert release_date(as_of) == released


def test_the_financial_report_was_not_public_before_december_2010():
    assert financial_release_date(date(2006, 6, 13)) == date(2010, 12, 3)
    assert financial_release_date(date(2015, 1, 6)) == release_date(date(2015, 1, 6))
