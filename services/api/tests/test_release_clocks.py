"""Clock times per publisher release (rule 9): stored once in UTC, right across daylight saving,
and the calendar by release, with bloc releases (several countries at once) as one row."""

# Fixtures and helpers imported from other test modules are used by name.
# ruff: noqa: F811

from datetime import UTC, date, datetime, timedelta

from app.data.release_clocks import CLOCKS, clock_for
from app.data.release_times import ESTIMATED, release_time
from app.jobs import build_calendar
from app.stores.macro import MacroSeriesRow, MacroStore, SeriesMeta, Vintage
from app.stores.taxonomy import EconomicEventRow
from tests.test_admin_api import app, factory_and_app  # noqa: F401
from tests.test_macro_api import db_session, ingested  # noqa: F401  (fixtures)

OPEN = date(9999, 12, 31)


def moment(release: str, day: date, source: str = "fred"):
    found = release_time("X", source, day, release)
    assert found is not None
    return found


def test_the_employment_report_is_0830_new_york_and_follows_the_clocks_change():
    summer = moment("Employment Situation", date(2026, 10, 30))  # EDT until 1 November
    winter = moment("Employment Situation", date(2026, 11, 6))  # EST
    assert summer.at == datetime(2026, 10, 30, 12, 30, tzinfo=UTC)
    assert winter.at == datetime(2026, 11, 6, 13, 30, tzinfo=UTC)
    assert winter.zone == "America/New_York"


def test_job_openings_come_out_at_10_not_0830_and_the_ecb_keeps_frankfurt_time():
    jolts = moment("Job Openings and Labor Turnover Survey", date(2026, 12, 1))
    assert jolts.at == datetime(2026, 12, 1, 15, 0, tzinfo=UTC)
    ecb_winter = moment("Monetary developments in the euro area", date(2026, 12, 30), "ecb")
    ecb_summer = moment("Monetary developments in the euro area", date(2026, 7, 29), "ecb")
    assert ecb_winter.at == datetime(2026, 12, 30, 9, 0, tzinfo=UTC)  # 10:00 CET
    assert ecb_summer.at == datetime(2026, 7, 29, 8, 0, tzinfo=UTC)  # 10:00 CEST
    assert ecb_winter.zone == "Europe/Berlin"
    fed = moment("H.4.1 Factors Affecting Reserve Balances", date(2026, 12, 10))
    assert fed.at == datetime(2026, 12, 10, 21, 30, tzinfo=UTC)  # 16:30 EST


def test_the_uk_and_euro_area_clocks_follow_their_own_daylight_saving():
    cpi = moment("ONS Consumer price inflation", date(2026, 12, 16), "ons")
    assert cpi.at == datetime(2026, 12, 16, 7, 0, tzinfo=UTC)  # 07:00 GMT
    summer = moment("ONS Consumer price inflation", date(2026, 7, 22), "ons")
    assert summer.at == datetime(2026, 7, 22, 6, 0, tzinfo=UTC)  # 07:00 BST
    hicp = moment("Eurostat HICP", date(2026, 12, 17), "eurostat")
    assert hicp.at == datetime(2026, 12, 17, 10, 0, tzinfo=UTC)  # 11:00 CET
    flash = moment("HICP (flash estimate, then final)", date(2026, 7, 31), "ecb")
    assert flash.at == datetime(2026, 7, 31, 9, 0, tzinfo=UTC)  # 11:00 CEST
    credit = moment("G.19 Consumer Credit", date(2026, 12, 7))
    assert credit.at == datetime(2026, 12, 7, 20, 0, tzinfo=UTC)  # 15:00 EST


def test_an_unrecorded_release_has_no_hour_rather_than_a_guess():
    assert clock_for("ons", "ONS Retail sales") is None  # not one of our releases
    assert clock_for("fred", "Surveys of Consumers") is None  # Michigan publishes dates only
    assert clock_for("fred", None) is None
    assert release_time("PAYEMS", "fred", date(2026, 12, 4), "Not a real release") is None


def test_every_clock_is_a_valid_time_in_a_real_zone():
    for (source, name), clock in CLOCKS.items():
        assert source and name
        assert 0 <= clock.hour < 24 and 0 <= clock.minute < 60
        assert clock.at(date(2026, 12, 9)).tzinfo is not None  # the zone name resolves


def test_an_estimated_day_never_carries_an_hour(db_session, ingested):
    # The fixture's UNRATE is filed under the BLS Employment Situation release.
    build_calendar.build(db_session, date(2026, 11, 12))
    row = db_session.query(EconomicEventRow).filter_by(status="scheduled").one()
    assert row.release_at is None and row.release_time_utc is None and row.time_zone is None
    assert row.time_source == ESTIMATED
    assert row.release_date.weekday() < 5


def add_country_series(session, series_id, country, publisher, release_name):
    MacroStore(session).replace_series(
        SeriesMeta(
            id=series_id,
            source="eurostat",
            title=f"{series_id} (test)",
            units="Percent",
            frequency="Monthly",
            seasonal_adjustment="Seasonally Adjusted",
            country=country,
            dimension="labour",
            last_updated=None,
            publisher=publisher,
            release_name=release_name,
        ),
        [Vintage(date(2026, 10, 1), date(2026, 12, 1), OPEN, 6.0)],
    )
    session.add(
        EconomicEventRow(
            series_id=series_id,
            period=date(2026, 10, 1),
            release_date=date(2026, 12, 1),
            release_at=datetime(2026, 12, 1, 10, 0, tzinfo=UTC),
            time_zone="Europe/Luxembourg",
            time_source="test calendar",
            status="released",
            actual_value=6.0,
        )
    )


def test_one_publisher_report_for_several_countries_is_one_bloc_row(db_session, client):
    for series_id, country in (("U_DE", "DE"), ("U_FR", "FR"), ("U_IT", "IT")):
        add_country_series(db_session, series_id, country, "Eurostat", "Eurostat Labour market")
    add_country_series(db_session, "HICP_DE", "DE", "Eurostat", "Eurostat HICP")  # another report
    db_session.commit()
    params = {"from": "2026-12-01", "to": "2026-12-01", "tz": "America/Toronto"}
    rows = client.get("/v1/macro/calendar/releases", params=params).json()
    by_name = {r["releaseName"]: r for r in rows}
    bloc = by_name["Eurostat Labour market"]
    assert bloc["kind"] == "bloc" and bloc["countries"] == ["DEU", "FRA", "ITA"]
    assert bloc["indicators"] == 3 and len(bloc["events"]) == 3
    assert bloc["releaseAt"] == "2026-12-01T10:00:00Z"
    assert bloc["releaseAtLocal"] == "2026-12-01T05:00:00-05:00"  # a Quebec clock
    assert bloc["status"] == "released"
    assert by_name["Eurostat HICP"]["kind"] == "release"
    assert by_name["Eurostat HICP"]["countries"] == ["DEU"]


def test_events_of_one_report_at_one_moment_group_and_a_later_moment_does_not(db_session, client):
    add_country_series(
        db_session, "A_US", "US", "U.S. Bureau of Labor Statistics", "Employment Situation"
    )
    add_country_series(
        db_session, "B_US", "US", "U.S. Bureau of Labor Statistics", "Employment Situation"
    )
    add_country_series(
        db_session, "C_US", "US", "U.S. Bureau of Labor Statistics", "Employment Situation"
    )
    late = db_session.query(EconomicEventRow).filter_by(series_id="C_US").one()
    late.release_at = late.release_at + timedelta(hours=2)
    db_session.commit()
    params = {"from": "2026-12-01", "to": "2026-12-01"}
    rows = client.get("/v1/macro/calendar/releases", params=params).json()
    assert sorted((r["kind"], r["indicators"]) for r in rows) == [("release", 1), ("release", 2)]
    assert [r["releaseAt"] for r in rows] == sorted(r["releaseAt"] for r in rows)
    assert (
        client.get("/v1/macro/calendar/releases", params={"tz": "Mars/Olympus"}).status_code == 422
    )


def test_the_reports_not_yet_held_have_a_real_zone_a_valid_hour_and_a_publisher_page():
    from app.data.release_clock_reports import REPORT_CLOCKS, REPORTS, report_clock

    assert len(REPORTS) == len(REPORT_CLOCKS)  # no report listed twice
    for report in REPORTS:
        hour, minute = report.at.split(":")
        assert 0 <= int(hour) < 24 and 0 <= int(minute) < 60, report.key
        assert report.evidence.startswith("https://"), report.key
        assert report.clock.at(date(2026, 12, 9)).tzinfo is not None, report.key
    assert report_clock("ISM", "Manufacturing PMI") is not None
    assert report_clock("University of Michigan", "Consumer sentiment") is None


def test_a_report_clock_follows_each_publishers_daylight_saving_not_a_fixed_offset():
    from app.data.release_clock_reports import report_clock

    ism = report_clock("ISM", "Manufacturing PMI")
    assert ism is not None
    assert ism.at(date(2026, 7, 1)) == datetime(2026, 7, 1, 14, 0, tzinfo=UTC)  # EDT
    assert ism.at(date(2026, 12, 1)) == datetime(2026, 12, 1, 15, 0, tzinfo=UTC)  # EST
    tokyo = report_clock("Bank of Japan", "Tankan")
    assert tokyo is not None and tokyo.at(date(2026, 12, 14)) == datetime(
        2026, 12, 13, 23, 50, tzinfo=UTC
    )  # 08:50 in Tokyo is the evening before in UTC, all year
    sydney = report_clock("ABS", "Labour force")
    assert sydney is not None
    assert sydney.at(date(2026, 12, 17)) == datetime(2026, 12, 17, 0, 30, tzinfo=UTC)  # AEDT
    assert sydney.at(date(2026, 7, 16)) == datetime(2026, 7, 16, 1, 30, tzinfo=UTC)  # AEST


def test_the_zew_and_ifo_publishers_hours_replace_the_third_party_guesses():
    from app.data.release_clock_reports import report_clock

    zew, ifo = report_clock("ZEW", "Economic Sentiment"), report_clock("ifo", "Business Climate")
    assert zew is not None and (zew.hour, zew.minute) == (11, 5)
    assert ifo is not None and (ifo.hour, ifo.minute) == (10, 30)


def add_release(session, series_id, country, at, release_date):
    add_country_series(session, series_id, country, "Cabinet Office", "GDP quarterly estimates")
    row = session.query(EconomicEventRow).filter_by(series_id=series_id).one()
    row.release_at, row.release_date = at, release_date
    row.time_zone = "Asia/Tokyo"


def test_a_release_sits_on_the_users_own_day_and_in_their_window_not_the_publishers(
    db_session, client
):
    # 08:30 in Tokyo on 10 December is 23:30 UTC on 9 December: 18:30 on the 9th in Toronto.
    add_release(
        db_session, "JP_GDP", "JP", datetime(2026, 12, 9, 23, 30, tzinfo=UTC), date(2026, 12, 10)
    )
    db_session.commit()
    path = "/v1/macro/calendar"
    toronto = {"tz": "America/Toronto", "from": "2026-12-09", "to": "2026-12-09"}
    [event] = client.get(path, params=toronto).json()
    assert event["releaseDate"] == "2026-12-10" and event["localDate"] == "2026-12-09"
    assert event["releaseAtLocal"] == "2026-12-09T18:30:00-05:00"
    assert (
        client.get(path, params={**toronto, "from": "2026-12-10", "to": "2026-12-10"}).json() == []
    )
    tokyo = {"tz": "Asia/Tokyo", "from": "2026-12-10", "to": "2026-12-10"}
    [event] = client.get(path, params=tokyo).json()
    assert event["localDate"] == "2026-12-10" and event["releaseAtLocal"].startswith(
        "2026-12-10T08:30"
    )
    assert client.get(path, params={**tokyo, "from": "2026-12-09", "to": "2026-12-09"}).json() == []


def test_the_releases_view_files_a_release_under_the_users_day_and_untimed_ones_lead(
    db_session, client
):
    add_release(
        db_session, "JP_GDP", "JP", datetime(2026, 12, 9, 23, 30, tzinfo=UTC), date(2026, 12, 10)
    )
    add_country_series(db_session, "NOTIME", "DE", "Eurostat", "Eurostat Labour market")
    untimed = db_session.query(EconomicEventRow).filter_by(series_id="NOTIME").one()
    untimed.release_at, untimed.release_date, untimed.time_zone = None, date(2026, 12, 9), None
    db_session.commit()
    params = {"tz": "America/Toronto", "from": "2026-12-09", "to": "2026-12-09"}
    rows = client.get("/v1/macro/calendar/releases", params=params).json()
    assert [r["releaseName"] for r in rows] == ["Eurostat Labour market", "GDP quarterly estimates"]
    assert {r["localDate"] for r in rows} == {"2026-12-09"}
    assert rows[0]["releaseAt"] is None  # no hour is recorded: the publisher's date stands


def test_a_released_figure_whose_day_qufin_worked_out_is_marked_and_has_no_hour(db_session, client):
    add_country_series(db_session, "WORKED", "DE", "Eurostat", "Eurostat Labour market")
    row = db_session.query(EconomicEventRow).filter_by(series_id="WORKED").one()
    row.time_source = "Eurostat release schedule, 11:00; date derived from the usual lag"
    db_session.commit()
    params = {"tz": "UTC", "from": "2026-12-01", "to": "2026-12-01"}
    [release] = client.get("/v1/macro/calendar/releases", params=params).json()
    assert release["status"] == "released"
    assert release["scheduleStatus"] == "estimated" and release["estimated"] is True
    assert release["releaseAt"] is None and release["releaseAtLocal"] is None


def test_a_released_figure_drops_an_hour_that_belongs_to_another_day(db_session):
    # US industrial production came out on 16 December and was filed under 24 November, the day a
    # schedule had given it before.
    MacroStore(db_session).replace_series(
        SeriesMeta(
            id="STALE",
            source="fred",
            title="Industrial Production (test)",
            units="Index",
            frequency="Monthly",
            seasonal_adjustment="Seasonally Adjusted",
            country="US",
            dimension="growth",
            last_updated=None,
            publisher="Federal Reserve Board",
            release_name="G.17",
        ),
        [
            Vintage(date(2026, 10, 1), date(2026, 11, 17), OPEN, 1.0),
            Vintage(date(2026, 11, 1), date(2026, 12, 16), OPEN, 2.0),
        ],
    )
    for period, at in (
        (date(2026, 10, 1), datetime(2026, 11, 17, 14, 15, tzinfo=UTC)),
        (date(2026, 11, 1), datetime(2026, 11, 24, 14, 15, tzinfo=UTC)),
    ):
        db_session.add(
            EconomicEventRow(
                series_id="STALE",
                period=period,
                release_date=at.date(),
                release_at=at,
                release_time_utc=at.time(),
                time_zone="America/New_York",
                time_source="Federal Reserve Board release schedule, 09:15",
                status="scheduled",
            )
        )
    db_session.commit()
    build_calendar.build(db_session, date(2027, 1, 1))
    rows = {
        r.period: r for r in db_session.query(EconomicEventRow).filter_by(series_id="STALE").all()
    }
    right, stale = rows[date(2026, 10, 1)], rows[date(2026, 11, 1)]
    assert right.release_date == date(2026, 11, 17) and right.release_at is not None
    assert stale.release_date == date(2026, 12, 16)
    assert stale.release_at is None and stale.release_time_utc is None
    assert stale.time_zone is None and stale.time_source is None


def test_a_retired_series_is_not_in_the_calendar(db_session, client):
    add_country_series(db_session, "GONE", "DE", "Eurostat", "Eurostat Labour market")
    db_session.get(MacroSeriesRow, "GONE").lifecycle = "retired"
    db_session.commit()
    params = {"tz": "UTC", "from": "2026-12-01", "to": "2026-12-01"}
    assert client.get("/v1/macro/calendar", params=params).json() == []
