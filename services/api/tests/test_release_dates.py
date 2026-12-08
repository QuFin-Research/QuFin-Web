"""Release dates the data suppliers publish (rule 9): FRED's release dates and Eurostat's own
calendar replace the date estimated from the usual lag."""

# Fixtures and helpers imported from other test modules are used by name.
# ruff: noqa: F811

from datetime import UTC, date, datetime

import httpx

from app.connectors.bea import BeaCalendarClient
from app.connectors.eurostat import EurostatCalendarClient, parse_ical_days
from app.connectors.fred import FredClient
from app.jobs import build_calendar, fetch_release_dates
from app.stores.db import as_utc
from app.stores.jobs import BlockStore
from app.stores.macro import MacroSeriesRow
from app.stores.release_dates import ReleaseDateStore
from app.stores.taxonomy import EconomicEventRow
from tests.test_admin_api import app, factory_and_app  # noqa: F401
from tests.test_macro_api import db_session, ingested  # noqa: F401  (fixtures)

TODAY = date(2026, 11, 12)
ICAL = (
    "BEGIN:VCALENDAR\r\nVERSION:2.0\r\n"
    "BEGIN:VEVENT\r\nDTSTART;VALUE=DATE:20261217\r\nSUMMARY:Inflation (HICP)\r\nEND:VEVENT\r\n"
    "BEGIN:VEVENT\r\nDTSTART;VALUE=DATE:20261201\r\n"
    "SUMMARY:Flash estimate inflation euro area\r\nEND:VEVENT\r\n"
    "BEGIN:VEVENT\r\nDTSTART;VALUE=DATE:20261208\r\n"
    "SUMMARY:First release sector accounts (households\\, and\r\n  businesses)\r\nEND:VEVENT\r\n"
    "BEGIN:VEVENT\r\nDTSTART;VALUE=DATE:20261105\r\nSUMMARY:Not one of ours\r\nEND:VEVENT\r\n"
    "END:VCALENDAR\r\n"
)


def fred_transport(fail_release=None):
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/series/release"):
            return httpx.Response(200, json={"releases": [{"id": 50, "name": "x"}]})
        if path.endswith("/release/dates"):
            if fail_release:
                return httpx.Response(500, text="boom")
            dates = ["2026-10-02", "2026-11-06", "2026-12-04", "2027-01-08"]
            return httpx.Response(
                200,
                json={"count": 4, "release_dates": [{"release_id": 50, "date": d} for d in dates]},
            )
        return httpx.Response(404)

    return httpx.MockTransport(handler)


def eurostat_transport():
    return httpx.MockTransport(lambda request: httpx.Response(200, text=ICAL))


def test_an_ical_calendar_gives_each_title_and_all_day_date_with_folded_lines_joined():
    events = parse_ical_days(ICAL)
    assert ("Inflation (HICP)", date(2026, 12, 17)) in events
    assert ("Flash estimate inflation euro area", date(2026, 12, 1)) in events
    assert (
        "First release sector accounts (households, and businesses)",
        date(2026, 12, 8),
    ) in events
    assert len(events) == 4


def test_the_store_replaces_dates_from_a_day_on_and_keeps_the_history_before_it(db_session):
    store = ReleaseDateStore(db_session)
    store.replace("fred", "CPI", [date(2026, 10, 10), date(2026, 11, 10)], date(2026, 10, 1))
    store.replace("fred", "CPI", [date(2026, 11, 12), date(2026, 12, 10)], date(2026, 11, 1))
    assert store.dates("fred", "CPI") == [
        date(2026, 10, 10),
        date(2026, 11, 12),
        date(2026, 12, 10),
    ]
    assert store.all() == {("fred", "CPI"): store.dates("fred", "CPI")}
    assert store.last_fetched() is not None


def test_fetching_stores_fred_dates_per_release_and_eurostat_titles_that_are_ours(
    db_session, ingested
):
    series = db_session.get(MacroSeriesRow, "UNRATE")
    series.release_name = "Employment Situation"
    db_session.commit()
    fred = FredClient("k", transport=fred_transport(), sleep=lambda _s: None)
    eurostat = EurostatCalendarClient(transport=eurostat_transport(), sleep=lambda _s: None)
    result = fetch_release_dates.fetch(db_session, TODAY, fred, eurostat)
    store = ReleaseDateStore(db_session)
    assert store.dates("fred", "Employment Situation") == [
        date(2026, 10, 2),
        date(2026, 11, 6),
        date(2026, 12, 4),
        date(2027, 1, 8),
    ]
    assert store.dates("eurostat", "Eurostat HICP") == [date(2026, 12, 17)]
    assert store.dates("ecb", "HICP (flash estimate, then final)") == [
        date(2026, 12, 1),
        date(2026, 12, 17),
    ]  # the flash estimate and the final figure are one report of the series
    assert result.failed == []
    assert ("eurostat", "Not one of ours") not in result.stored


def test_one_release_that_fails_is_reported_and_a_blocked_supplier_is_not_asked(
    db_session, ingested
):
    series = db_session.get(MacroSeriesRow, "UNRATE")
    series.release_name = "Employment Situation"
    db_session.commit()
    failing = FredClient("k", transport=fred_transport(fail_release=True), sleep=lambda _s: None)
    result = fetch_release_dates.fetch(db_session, TODAY, failing, None)
    assert result.stored == {} and len(result.failed) == 1
    assert "Employment Situation" in result.failed[0]
    BlockStore(db_session).block("fred", "returned 403", datetime(2026, 11, 1, tzinfo=UTC))
    asked = []

    def never(request: httpx.Request) -> httpx.Response:
        asked.append(request.url.path)
        return httpx.Response(200, json={})

    blocked = FredClient("k", transport=httpx.MockTransport(never), sleep=lambda _s: None)
    fetch_release_dates.fetch(db_session, TODAY, blocked, None)
    assert asked == []  # rule 28: a supplier that refused is not called


def scheduled(db_session):
    return db_session.query(EconomicEventRow).filter_by(status="scheduled").one()


def test_the_calendar_uses_the_suppliers_date_and_falls_back_to_the_estimate(db_session, ingested):
    series = db_session.get(MacroSeriesRow, "UNRATE")
    series.release_name = "Employment Situation"
    db_session.commit()
    build_calendar.build(db_session, TODAY)
    assert scheduled(db_session).release_date == date(2026, 11, 4)  # estimated from the lag
    ReleaseDateStore(db_session).replace(
        "fred",
        "Employment Situation",
        [date(2026, 10, 3), date(2026, 11, 6), date(2026, 12, 4)],
        date(2026, 10, 1),
    )
    build_calendar.build(db_session, TODAY)
    row = scheduled(db_session)
    assert row.release_date == date(2026, 11, 6)  # the first date after the last release (3 Oct)
    assert as_utc(row.release_at) == datetime(2026, 11, 6, 13, 30, tzinfo=UTC)  # 08:30 New York
    assert "date derived" not in (row.time_source or "")


def bea_transport(payload):
    return httpx.MockTransport(lambda request: httpx.Response(200, json=payload))


BEA_FILE = {
    "Gross Domestic Product": {
        "release_dates": [
            "2027-01-28T13:30:00+00:00",
            "2027-01-28T13:30:00+00:00",  # repeated in the file
            "2027-07-29T12:30:00+00:00",  # 08:30 New York in summer
        ]
    },
    "Personal Income and Outlays": {
        "release_dates": ["2027-01-29T13:30:00+00:00", "2027-01-22T15:00:00+00:00"]
    },
    "Space Economy Statellite Account": {"release_dates": ["2027-03-31T14:00:00+00:00"]},
    "file_last_updated": "2026-10-22T12:48:27.656675",
}


def test_bea_dates_join_the_ones_held_for_the_release_and_only_08_30_new_york_counts(db_session):
    store = ReleaseDateStore(db_session)
    store.replace("fred", "Gross Domestic Product", [date(2026, 12, 23)], date(2026, 11, 1))
    bea = BeaCalendarClient(transport=bea_transport(BEA_FILE), sleep=lambda _s: None)
    result = fetch_release_dates.fetch(db_session, TODAY, None, None, bea)
    assert store.dates("fred", "Gross Domestic Product") == [
        date(2026, 12, 23),
        date(2027, 1, 28),
        date(2027, 7, 29),
    ]
    # the 10:00 New York companion entry is not the monthly release
    assert store.dates("fred", "Personal Income and Outlays") == [date(2027, 1, 29)]
    assert ("fred", "Gross Domestic Product") in result.stored
    assert not result.failed


def test_a_blocked_bea_is_not_asked_and_a_bad_file_is_reported(db_session):
    bea = BeaCalendarClient(transport=bea_transport(["not", "a", "dict"]), sleep=lambda _s: None)
    result = fetch_release_dates.fetch(db_session, TODAY, None, None, bea)
    assert result.failed and not result.stored
    BlockStore(db_session).block("bea", "returned 403", datetime(2026, 11, 12, tzinfo=UTC))
    asked = []
    counting = BeaCalendarClient(
        transport=httpx.MockTransport(lambda r: asked.append(r) or httpx.Response(200, json={})),
        sleep=lambda _s: None,
    )
    fetch_release_dates.fetch(db_session, TODAY, None, None, counting)
    assert asked == []
