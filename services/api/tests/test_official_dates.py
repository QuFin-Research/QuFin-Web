"""An estimated release day is never shown as the publisher's (rules 9 and 12)."""

# ruff: noqa: F811

from datetime import UTC, date, datetime, timedelta

import pytest

from app.data.official_dates import OFFICIAL_BY_PERIOD, OFFICIAL_DATES
from app.data.published_calendars import EUROSTAT_TITLES, eurostat_title
from app.data.release_clocks import clock_for
from app.data.release_times import ESTIMATED
from app.data.schedule_status import schedule_status
from app.jobs import build_calendar, refresh
from app.jobs.build_calendar import _not_before, published_after
from app.stores.db import as_utc
from app.stores.taxonomy import EconomicEventRow
from tests.test_macro_api import db_session, ingested  # noqa: F401  (fixtures)

# The publisher prints the day and no time, so none is claimed (rule 12).
NO_HOUR = {("worldbank", "Commodity Price Data (The Pink Sheet)")} | {
    key for key in OFFICIAL_DATES if key[0] == "singstat"
}
US_HEADLINES = (
    "Employment Situation",
    "Job Openings and Labor Turnover Survey",
    "Consumer Price Index",
    "Producer Price Index",
    "Employment Cost Index",
    "G.17 Industrial Production and Capacity Utilization",
)


def scheduled(session):
    return session.query(EconomicEventRow).filter_by(status="scheduled").one()


@pytest.mark.parametrize("key", OFFICIAL_DATES)
def test_official_days_are_ordered_working_days_with_a_known_hour(key):
    days = OFFICIAL_DATES[key]
    assert list(days) == sorted(set(days))
    assert all(d.weekday() < 5 for d in days)
    assert key in NO_HOUR or clock_for(*key) is not None


@pytest.mark.parametrize("name", US_HEADLINES)
def test_the_us_headlines_do_not_run_out_of_official_days(name):
    # Failing here means: read the publisher's new schedule and add its days.
    assert OFFICIAL_DATES[("fred", name)][-1] > date.today() + timedelta(days=45)


def test_the_jobs_report_is_on_the_day_the_bls_gives(db_session, ingested, monkeypatch):
    # The fixture ends in 2026, so the list is taken to cover that autumn too.
    monkeypatch.setattr(build_calendar, "COVERS_FROM", date(2026, 1, 1))
    key = ("fred", "Employment Situation")
    monkeypatch.setitem(build_calendar.OFFICIAL_DATES, key, (date(2027, 1, 8),))
    build_calendar.build(db_session, date(2026, 11, 12))
    row = scheduled(db_session)
    assert row.release_date == date(2027, 1, 8)
    assert as_utc(row.release_at) == datetime(2027, 1, 8, 13, 30, tzinfo=UTC)
    assert row.time_source == "BLS release schedule, 08:30"


def test_a_release_due_before_the_lists_begin_is_not_given_their_first_day(db_session, ingested):
    build_calendar.build(db_session, date(2026, 11, 12))
    assert scheduled(db_session).release_date.year == 2026


def test_the_real_schedule_has_the_january_reports():
    assert OFFICIAL_DATES[("fred", "Employment Situation")][0] == date(2027, 1, 8)
    assert OFFICIAL_DATES[("statcan", "Statistics Canada Labour Force Survey")] == (
        date(2027, 1, 8),
    )


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2027, 1, 1), date(2027, 1, 1)),  # a Friday stays
        (date(2027, 1, 2), date(2027, 1, 4)),
        (date(2027, 1, 3), date(2027, 1, 4)),
    ],
)
def test_an_estimate_on_a_weekend_moves_to_the_monday(day, expected):
    assert build_calendar.working_day(day) == expected


def test_an_estimated_day_is_still_asked_at_the_publishers_hour(db_session, ingested, monkeypatch):
    monkeypatch.setattr(build_calendar, "OFFICIAL_DATES", {})
    build_calendar.build(db_session, date(2026, 11, 12))
    row = scheduled(db_session)
    assert row.time_source == ESTIMATED and row.release_at is None
    morning = datetime.combine(row.release_date, datetime.min.time(), UTC)
    moment = refresh.upcoming_releases(db_session, morning)[row.series_id]
    assert moment.date() == row.release_date and moment.minute == 30
    assert row.series_id not in refresh.upcoming_releases(db_session, morning - timedelta(days=5))


def test_a_eurostat_day_long_past_is_not_a_late_countrys_next_release():
    today = date(2027, 1, 1)
    assert build_calendar._since("eurostat", date(2026, 10, 5), today) == date(2026, 12, 25)
    assert build_calendar._since("eurostat", date(2026, 12, 30), today) == date(2026, 12, 30)
    assert build_calendar._since("fred", date(2026, 10, 5), today) == date(2026, 10, 5)


@pytest.mark.parametrize(
    ("released", "given", "source", "frequency", "expected"),
    [
        (False, "BLS release schedule, 08:30", "fred", "Monthly", "confirmed"),
        (False, None, "singstat", "Monthly", "confirmed"),  # a day and no hour
        # A figure that is out keeps the mark when no publisher gave its day.
        (True, ESTIMATED, "oecd", "Monthly", "estimated"),
        (True, None, "eurostat", "Monthly", "estimated"),
        (
            True,
            "Eurostat release schedule, 11:00; date derived from the usual lag",
            "eurostat",
            "Monthly",
            "estimated",
        ),
        (True, None, "fred", "Monthly", "confirmed"),  # ALFRED records the day
        (True, "European Central Bank release schedule, 10:00", "ecb", "Monthly", "confirmed"),
        (False, ESTIMATED, "abs", "Monthly", "estimated"),
        (False, ESTIMATED, "worldbank", "Annual", "not_scheduled"),
        (False, ESTIMATED, "oecd", "Monthly", "unavailable"),
        (False, ESTIMATED, "imf", "Annual", "unavailable"),
    ],
)
def test_a_missing_day_says_why(released, given, source, frequency, expected):
    status, note = schedule_status(released, given, source, frequency)
    assert status == expected
    assert (note is None) == (status in ("confirmed", "estimated"))


def test_eurostat_titles_are_matched_through_stray_spaces_and_quarters():
    title = "First release sector accounts (households\ufffdand businesses)"
    assert eurostat_title(title) in EUROSTAT_TITLES
    assert eurostat_title("Labour Force Survey (LFS) Q4/2026 main indicators") in EUROSTAT_TITLES
    assert eurostat_title("Labour Force Survey (LFS) Q1/2027 Flows") not in EUROSTAT_TITLES


def test_a_country_ahead_of_eurostats_release_waits_for_the_next_one():
    december, dates = date(2026, 12, 1), [date(2027, 1, 7), date(2027, 2, 4)]
    floor = _not_before(december, "Monthly", [60, 59, 61, 700])  # 700: a first load
    assert published_after(dates, floor - timedelta(days=1)) == date(2027, 2, 4)
    floor = _not_before(date(2026, 11, 1), "Monthly", [66, 67, 68])
    assert published_after(dates, floor - timedelta(days=1)) == date(2027, 1, 7)
    assert _not_before(december, "Monthly", [700]) is None


def test_a_day_typed_with_its_period_comes_after_that_period_began():
    for (source, release, frequency), days in OFFICIAL_BY_PERIOD.items():
        assert frequency in ("M", "Q"), release
        assert list(days.values()) == sorted(days.values()), (source, release)
        assert all(period.day == 1 and day > period for period, day in days.items()), release


def test_a_quarterly_series_does_not_take_the_monthly_reports_day():
    assert ("censtatd", "C&SD labour force statistics", "Q") not in OFFICIAL_BY_PERIOD
