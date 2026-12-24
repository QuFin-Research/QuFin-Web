"""BEA Data API connector and ingest: parsing, units, errors, the key kept out, catalog."""

# Fixtures imported from test_macro_api are used by name, which ruff reads as redefinition.
# ruff: noqa: F811

from datetime import date

import httpx
import pytest

from app.connectors.bea import BeaClient, BeaError
from app.data.bea_calendar import quarterly_release
from app.data.bea_ids import BEA_BY_ID, BEA_SERIES
from app.data.indicator_concepts import CONCEPTS
from app.data.macro_catalog import BY_ID
from app.jobs import ingest_bea
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

KEY = "k-secret-123"


def row(period, value, unit="USD", mult="6"):
    return {
        "TimeSeriesDescription": "Balance on goods; quarterly seasonally adjusted",
        "TimePeriod": period,
        "CL_UNIT": unit,
        "UNIT_MULT": mult,
        "DataValue": value,
    }


def payload(rows):
    return {"BEAAPI": {"Results": {"Data": rows}}}


def client_for(handler):
    return BeaClient(KEY, transport=httpx.MockTransport(handler), sleep=lambda _s: None)


def test_quarters_are_read_as_their_first_day_with_thousands_separators_and_a_start():
    seen = []

    def handler(request):
        seen.append(request.url.params)
        rows = [row("2026Q2", "-291,302"), row("2025Q4", "-260000"), row("1989Q4", "-1")]
        return httpx.Response(200, json=payload(rows))

    data = client_for(handler).ita("BalGds", date(1990, 1, 1))
    assert data.observations == [(date(2025, 10, 1), -260000.0), (date(2026, 4, 1), -291302.0)]
    assert data.units == "Millions of Dollars"
    assert seen[0]["Indicator"] == "BalGds" and seen[0]["Frequency"] == "QSA"
    assert seen[0]["AreaOrCountry"] == "AllCountries"


def test_the_position_is_asked_for_the_end_of_quarter_levels():
    seen = []

    def handler(request):
        seen.append(request.url.params)
        return httpx.Response(200, json=payload([row("2026Q2", "-22420319")]))

    client_for(handler).iip("Net")
    assert seen[0]["DatasetName"] == "IIP" and seen[0]["Component"] == "Pos"
    assert seen[0]["TypeOfInvestment"] == "Net" and seen[0]["Frequency"] == "QNSA"


@pytest.mark.parametrize(
    "rows",
    [
        [row("2026Q2", "1", unit="EUR")],  # not dollars
        [row("2026Q2", "1", mult="3")],  # not millions
        [row("2026", "1")],  # not a quarter
        [row("2026Q2", "abc")],  # not a number
        [],  # nothing
    ],
)
def test_a_response_that_is_not_millions_of_dollars_by_quarter_is_refused(rows):
    with pytest.raises(BeaError):
        client_for(lambda r: httpx.Response(200, json=payload(rows))).ita("BalGds")


def test_an_error_from_bea_is_reported_without_the_key():
    body = {"BEAAPI": {"Results": {"Error": {"APIErrorDescription": "Invalid UserID"}}}}
    with pytest.raises(BeaError) as caught:
        client_for(lambda r: httpx.Response(200, json=body)).ita("BalGds")
    assert "Invalid UserID" in str(caught.value) and KEY not in str(caught.value)


def test_a_refusal_stops_the_run_and_the_key_is_not_in_the_error():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(403)

    client = client_for(handler)
    with pytest.raises(BeaError) as caught:
        client.ita("BalGds")
    assert KEY not in str(caught.value)
    with pytest.raises(BeaError):
        client.ita("BalServ")
    assert len(calls) == 1  # rule 28: never asked again after a refusal


def test_codes_are_checked_before_a_request_is_made():
    client = client_for(lambda r: pytest.fail("no request"))
    with pytest.raises(BeaError):
        client.ita("Bal Gds&x=1")
    with pytest.raises(BeaError):
        client.iip("../Net")


def test_a_quarter_is_dated_by_the_last_weekday_of_the_sixth_month_from_its_start():
    assert quarterly_release(date(2026, 4, 1)) == date(2026, 9, 30)
    assert quarterly_release(date(2026, 7, 1)) == date(2026, 12, 31)
    assert quarterly_release(date(2026, 10, 1)) == date(2027, 3, 31)


def test_every_bea_series_is_in_the_catalog_with_a_concept_and_a_unit():
    from app.data.series_units import SERIES_UNITS

    assert len(BEA_SERIES) == 13
    for spec in BEA_SERIES:
        assert BY_ID[spec.id].source == "bea" and BY_ID[spec.id].country == "US"
        assert spec.concept in CONCEPTS
        assert SERIES_UNITS[spec.id] == ("amount_currency", "USD")


def test_ingest_stores_the_series_with_bea_as_its_publisher(db_session):
    def handler(request):
        return httpx.Response(
            200, json=payload([row("2026Q1", "-250930"), row("2026Q2", "-291302")])
        )

    results = ingest_bea.ingest(
        client_for(handler), db_session, ["BEA_ITA_BALGDS", "BOPGSTB"], today=date(2026, 12, 9)
    )
    assert results[0].error is None and results[0].rows == 2
    assert results[1].error == "not a BEA series in the catalog"  # FRED serves it
    meta = MacroStore(db_session).get_series("BEA_ITA_BALGDS")
    assert meta.source_name == "Bureau of Economic Analysis (US)"
    assert meta.release_name == "U.S. International Transactions and Investment Position"
    assert BEA_BY_ID["BEA_ITA_BALGDS"].dataset == "ITA"


def test_one_failing_series_does_not_stop_the_others(db_session):
    def handler(request):
        if request.url.params["Indicator"] == "BalServ":
            return httpx.Response(200, json={"BEAAPI": {"Error": {"APIErrorDescription": "x"}}})
        return httpx.Response(200, json=payload([row("2026Q2", "1")]))

    results = ingest_bea.ingest(
        client_for(handler),
        db_session,
        ["BEA_ITA_BALGDS", "BEA_ITA_BALSERV", "BEA_ITA_EXPGDS"],
        today=date(2026, 12, 9),
    )
    assert [r.error is None for r in results] == [True, False, True]
