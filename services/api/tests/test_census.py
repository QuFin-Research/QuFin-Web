"""Census Bureau connector, calendar and ingest: parsing, refusals, key, catalog, release dates."""

# Fixtures imported from test_macro_api are used by name, which ruff reads as redefinition.
# ruff: noqa: F811

from datetime import UTC, date, datetime

import httpx
import pytest

from app.connectors.census import (
    CensusCalendarClient,
    CensusClient,
    CensusError,
    parse_calendar,
    parse_period,
)
from app.data.census_calendar import RELEASES, factory, retail, vacancies
from app.data.census_ids import CENSUS_BY_ID, CENSUS_RELEASES, CENSUS_SERIES, RETAIL
from app.data.indicator_concepts import CONCEPTS
from app.data.macro_catalog import BY_ID
from app.data.release_clocks import clock_for
from app.data.series_units import SERIES_UNITS
from app.jobs import fetch_release_dates, ingest_census
from app.stores.jobs import BlockStore
from app.stores.macro import MacroStore
from app.stores.release_dates import ReleaseDateStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

KEY = "census-secret-key-1"
HEAD = ["cell_value", "error_data", "time", "data_type_code", "category_code", "us"]


def table(*rows):
    return [HEAD, *rows]


def client_for(handler):
    return CensusClient(KEY, transport=httpx.MockTransport(handler), sleep=lambda _s: None)


def test_periods_are_read_as_their_first_day():
    assert parse_period("2026-09") == date(2026, 9, 1)
    assert parse_period("2026-Q3") == date(2026, 7, 1)
    with pytest.raises(CensusError):
        parse_period("2026")


def test_a_series_is_sorted_and_drops_standard_errors_and_unavailable_values():
    seen = []

    def handler(request):
        seen.append(request.url.params)
        return httpx.Response(
            200,
            json=table(
                ["746,637", "no", "2026-09", "SM", "44X72", "1"],
                ["159177", "no", "1992-01", "SM", "44X72", "1"],
                ["1.2", "yes", "2026-09", "E_SM", "44X72", "1"],
                ["(NA)", "no", "2026-08", "SM", "44X72", "1"],
            ),
        )

    data = client_for(handler).series("marts", "SM", "44X72", True, date(1992, 1, 1))
    assert data.observations == [(date(1992, 1, 1), 159177.0), (date(2026, 9, 1), 746637.0)]
    assert seen[0]["data_type_code"] == "SM" and seen[0]["seasonally_adj"] == "yes"
    assert seen[0]["time"] == "from 1992-01" and seen[0]["for"] == "us:*"
    assert "time_slot_id" in seen[0]["get"]  # without it most datasets answer 400


def test_a_quarterly_series_asks_from_a_quarter_not_a_month():
    seen = []

    def handler(request):
        seen.append(request.url.params)
        return httpx.Response(200, json=table(["7.6", "no", "2026-Q3", "RVR", "RATE", "1"]))

    data = client_for(handler).series("hv", "RVR", "RATE", False, date(1992, 1, 1), quarterly=True)
    assert seen[0]["time"] == "from 1992-Q1"
    assert data.observations == [(date(2026, 7, 1), 7.6)]


@pytest.mark.parametrize(
    "body",
    [
        [],
        [HEAD],
        {"error": "x"},
        [["a", "b"], ["1", "2"]],
        table(["abc", "no", "2026-09", "SM", "44X72", "1"]),
        table(["1", "no", "Sep 2026", "SM", "44X72", "1"]),
        table(["(NA)", "no", "2026-09", "SM", "44X72", "1"]),
    ],
)
def test_a_response_that_is_not_a_table_of_values_is_refused(body):
    with pytest.raises(CensusError):
        client_for(lambda r: httpx.Response(200, json=body)).series("marts", "SM", "44X72", True)


def test_a_refusal_stops_the_run_and_the_key_is_not_in_the_error():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(403, text=f"invalid key {KEY}")

    client = client_for(handler)
    with pytest.raises(CensusError) as caught:
        client.series("marts", "SM", "44X72", True)
    assert KEY not in str(caught.value)
    with pytest.raises(CensusError):
        client.series("marts", "SM", "441", True)
    assert len(calls) == 1  # rule 28


def test_codes_are_checked_before_a_request_is_made():
    client = client_for(lambda r: pytest.fail("no request"))
    with pytest.raises(CensusError):
        client.series("marts/../x", "SM", "44X72", True)
    with pytest.raises(CensusError):
        client.series("marts", "SM&x=1", "44X72", True)


CALENDAR = """
<table><tr><th>Indicator</th><th>Release Date</th><th>Time</th><th>Period</th></tr>
<tr><td><a href="/x">Advance Monthly Sales for Retail
   and Food Services</a></td><td>January 14, 2027</td><td>8:30 AM</td><td>December 2026</td></tr>
<tr><td>Construction Spending (Construction Put in Place)</td><td>February 1, 2027</td>
<td>10:00 AM</td><td>December 2026</td></tr>
<tr><td>Something else</td><td>not a date</td><td>10:00 AM</td><td>x</td></tr></table>
"""


def test_the_schedule_table_gives_a_title_and_a_day_per_row():
    assert parse_calendar(CALENDAR) == [
        (RETAIL, date(2027, 1, 14)),
        ("Construction Spending (Construction Put in Place)", date(2027, 2, 1)),
    ]


def test_calendar_dates_are_stored_for_our_releases_only(db_session):
    census = CensusCalendarClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, text=CALENDAR)),
        sleep=lambda _s: None,
    )
    result = fetch_release_dates.fetch(db_session, date(2026, 12, 9), census=census)
    store = ReleaseDateStore(db_session)
    assert store.dates("census", RETAIL) == [date(2027, 1, 14)]
    assert ("census", RETAIL) in result.stored and not result.failed


def test_a_blocked_census_is_not_asked(db_session):
    BlockStore(db_session).block("census", "returned 403", datetime(2026, 11, 1, tzinfo=UTC))
    asked = []
    census = CensusCalendarClient(
        transport=httpx.MockTransport(lambda r: asked.append(r) or httpx.Response(200, text="")),
        sleep=lambda _s: None,
    )
    fetch_release_dates.fetch(db_session, date(2026, 12, 9), census=census)
    assert asked == []


def test_a_period_is_dated_a_few_days_after_its_usual_release():
    assert retail(date(2026, 9, 1)) == date(2026, 10, 20)  # published mid-October
    assert factory(date(2026, 9, 1)) == date(2026, 11, 10)  # published 4 November
    assert vacancies(date(2026, 7, 1)) == date(2026, 10, 30)  # a Friday; published late October
    assert set(RELEASES) == {s.dataset for s in CENSUS_SERIES}


def test_every_census_series_is_in_the_catalog_with_a_concept_a_unit_and_a_clock():
    assert len(CENSUS_SERIES) == 22
    for spec in CENSUS_SERIES:
        assert BY_ID[spec.id].source == "census" and BY_ID[spec.id].country == "US"
        assert spec.concept in CONCEPTS
        assert SERIES_UNITS[spec.id] == (spec.unit_kind, spec.currency)
        assert spec.release in CENSUS_RELEASES
        assert clock_for("census", spec.release) is not None


def test_ingest_stores_the_series_with_the_census_bureau_as_publisher(db_session):
    def handler(request):
        return httpx.Response(
            200,
            json=table(
                ["746637", "no", "2026-08", "SM", "44X72", "1"],
                ["750000", "no", "2026-09", "SM", "44X72", "1"],
            ),
        )

    ids = ["CENSUS_MARTS_SM_44X72", "RRSFS"]
    results = ingest_census.ingest(client_for(handler), db_session, ids, today=date(2026, 12, 9))
    assert results[0].error is None and results[0].rows == 2
    assert results[1].error == "not a Census series in the catalog"
    meta = MacroStore(db_session).get_series("CENSUS_MARTS_SM_44X72")
    assert meta.source_name == "U.S. Census Bureau" and meta.release_name == RETAIL
    assert CENSUS_BY_ID["CENSUS_MARTS_SM_44X72"].seasonally_adjusted


def test_one_failing_series_does_not_stop_the_others(db_session):
    def handler(request):
        if request.url.params["category_code"] == "44Y72":
            return httpx.Response(200, json=[])
        return httpx.Response(200, json=table(["1", "no", "2026-09", "SM", "x", "1"]))

    ids = ["CENSUS_MARTS_SM_44X72", "CENSUS_MARTS_SM_44Y72", "CENSUS_MARTS_SM_441"]
    results = ingest_census.ingest(client_for(handler), db_session, ids, today=date(2026, 12, 9))
    assert [r.error is None for r in results] == [True, False, True]
