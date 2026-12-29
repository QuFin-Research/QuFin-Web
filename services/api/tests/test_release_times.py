"""Release moments: the publisher's hour stored once in UTC, shown in any zone, and a refresh that
asks nothing before a known release and then asks closely (rules 9, 28 and 35)."""

# Fixtures and helpers imported from other test modules are used by name.
# ruff: noqa: F811

from datetime import UTC, date, datetime, timedelta

from app.data.release_times import release_day, release_time, to_local, valid_zone
from app.jobs import build_calendar, refresh
from app.stores.taxonomy import EconomicEventRow
from tests.test_admin_api import TODAY, app, factory_and_app, store_series  # noqa: F401
from tests.test_macro_api import db_session, ingested  # noqa: F401  (fixtures)

NOW = datetime(2026, 10, 25, 9, 0, tzinfo=UTC)  # September's figures are due (TODAY)


def test_the_eia_weekly_report_is_wednesday_1030_new_york_and_thursday_noon_after_a_holiday():
    winter = release_time("WCESTUS1", "eia", date(2026, 12, 9))  # a Wednesday, EST
    assert winter is not None and winter.at == datetime(2026, 12, 9, 15, 30, tzinfo=UTC)
    summer = release_time("WCESTUS1", "eia", date(2026, 7, 8))  # a Wednesday, EDT
    assert summer is not None and summer.at == datetime(2026, 7, 8, 14, 30, tzinfo=UTC)
    holiday = release_time("WCESTUS1", "eia", date(2026, 11, 12))  # the Thursday after Veterans Day
    assert holiday is not None and holiday.at == datetime(2026, 11, 12, 17, 0, tzinfo=UTC)
    assert holiday.zone == "America/New_York"


def test_the_week_ending_decides_the_eia_day_and_treasury_monthlies_are_3pm_new_york():
    assert release_day("WCESTUS1", "eia", date(2026, 11, 6)) == date(2026, 11, 12)  # holiday week
    assert release_day("WCESTUS1", "eia", date(2026, 12, 4)) == date(2026, 12, 9)
    day = release_day("TREAS_INTEREST_EXPENSE", "treasury", date(2026, 10, 1))
    assert day == date(2026, 11, 5)
    moment = release_time("TREAS_INTEREST_EXPENSE", "treasury", day)
    assert moment is not None and moment.at == datetime(2026, 11, 5, 20, 0, tzinfo=UTC)


def test_a_series_without_a_recorded_hour_has_none_rather_than_a_guess():
    assert release_time("UNRATE", "fred", date(2026, 12, 5)) is None
    assert release_time("TREAS_DEBT_TOTAL", "treasury", date(2026, 12, 5)) is None
    assert release_day("UNRATE", "fred", date(2026, 11, 1)) is None


def test_one_moment_reads_right_on_a_german_and_a_quebec_clock():
    moment = datetime(2026, 12, 9, 15, 30, tzinfo=UTC)
    assert to_local(moment, "Europe/Berlin").isoformat() == "2026-12-09T16:30:00+01:00"
    assert to_local(moment, "America/Toronto").isoformat() == "2026-12-09T10:30:00-05:00"
    summer = datetime(2026, 7, 8, 14, 30, tzinfo=UTC)
    assert to_local(summer, "Europe/Berlin").isoformat() == "2026-07-08T16:30:00+02:00"
    assert valid_zone("Europe/Berlin") and not valid_zone("Mars/Olympus")


def schedule(factory, at):
    with factory() as session:
        session.add(
            EconomicEventRow(
                series_id="UNRATE",
                period=date(2026, 10, 1),
                release_date=at.date(),
                release_at=at,
                time_zone="America/New_York",
                time_source="test calendar",
                status="scheduled",
            )
        )
        session.commit()


def asked_ids(factory, settings, now):
    with factory() as session:
        steps = refresh.plan(session, settings, TODAY, now=now)
        refresh.record_attempts(session, steps, now)
    return [i for s in steps for i in s.series_ids]


def test_nothing_is_asked_before_the_release_then_every_two_minutes_for_half_an_hour(
    factory_and_app,
):
    factory, app = factory_and_app
    store_series(factory)  # September is due (late estimate) but the calendar says 10:00
    release = NOW + timedelta(hours=1)
    schedule(factory, release)
    settings = app.state.settings
    assert asked_ids(factory, settings, NOW) == []
    assert asked_ids(factory, settings, release - timedelta(seconds=1)) == []
    assert asked_ids(factory, settings, release) == ["UNRATE"]
    assert asked_ids(factory, settings, release + timedelta(seconds=90)) == []
    assert asked_ids(factory, settings, release + timedelta(minutes=2)) == ["UNRATE"]


def test_a_release_the_late_estimate_puts_tomorrow_is_asked_at_its_real_moment(factory_and_app):
    factory, app = factory_and_app
    store_series(factory)
    release = datetime(2026, 10, 21, 12, 30, tzinfo=UTC)  # before the late estimate of the 22nd
    schedule(factory, release)
    with factory() as session:
        steps = refresh.plan(session, app.state.settings, date(2026, 10, 21), now=release)
    assert [i for s in steps for i in s.series_ids] == ["UNRATE"]


def test_after_the_window_the_usual_back_off_tiers_take_over(factory_and_app):
    factory, app = factory_and_app
    store_series(factory)
    release = NOW - timedelta(hours=1)  # the window ended 30 minutes ago
    schedule(factory, release)
    assert asked_ids(factory, app.state.settings, NOW) == ["UNRATE"]  # due by the late estimate
    assert asked_ids(factory, app.state.settings, NOW + timedelta(minutes=2)) == []  # 15 min tier


def test_the_watcher_sleeps_until_the_next_release_but_never_more_than_15_minutes(
    factory_and_app,
):
    factory, _ = factory_and_app
    store_series(factory)
    with factory() as session:
        assert refresh.seconds_to_next_tick(session, NOW) == 900
        late = NOW + timedelta(minutes=8)  # a run ended at :08: the next look is still at :15
        assert refresh.seconds_to_next_tick(session, late) == 420
    schedule(factory, NOW + timedelta(minutes=5))
    with factory() as session:
        assert refresh.seconds_to_next_tick(session, NOW) == 300
        in_window = NOW + timedelta(minutes=5, seconds=10)
        assert refresh.seconds_to_next_tick(session, in_window) == 120


def test_the_calendar_carries_the_release_moment_and_the_endpoint_shows_it_in_the_users_zone(
    db_session, ingested, client
):
    build_calendar.build(db_session, date(2026, 11, 1))
    row = db_session.query(EconomicEventRow).filter_by(status="scheduled").one()
    row.release_at = datetime(2026, 12, 9, 15, 30, tzinfo=UTC)
    row.release_date = date(2026, 12, 9)
    row.time_zone, row.time_source = "America/New_York", "test calendar"
    db_session.commit()
    window = {"from": "2026-12-01", "to": "2026-12-31"}
    [berlin] = client.get("/v1/macro/calendar", params={**window, "tz": "Europe/Berlin"}).json()
    assert berlin["releaseAt"].startswith("2026-12-09T15:30:00")
    assert berlin["releaseAtLocal"] == "2026-12-09T16:30:00+01:00"
    assert (berlin["timeZone"], berlin["publisherTimeZone"]) == (
        "Europe/Berlin",
        "America/New_York",
    )
    [quebec] = client.get("/v1/macro/calendar", params={**window, "tz": "America/Toronto"}).json()
    assert quebec["releaseAtLocal"] == "2026-12-09T10:30:00-05:00"
    [default] = client.get("/v1/macro/calendar", params=window).json()
    assert default["timeZone"] == "UTC" and default["releaseAtLocal"] == "2026-12-09T15:30:00Z"
    assert client.get("/v1/macro/calendar", params={"tz": "Mars/Olympus"}).status_code == 422
