from datetime import date

import httpx
import pytest

from app.connectors.scb import ScbClient, ScbError, parse_period, parse_series
from app.data.se_ids import SCB_PUBLISHER
from app.domain.units import classify
from app.jobs.ingest_national import ingest_scb
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)


def table(codes, values, size=None):
    index = {code: n for n, code in enumerate(codes)}
    return {
        "size": size or [1, 1, len(codes)],
        "dimension": {"Tid": {"category": {"index": index}}},
        "value": values,
    }


def test_months_and_quarters_are_dated_by_their_first_month():
    assert parse_period("2026M10") == date(2026, 10, 1)
    assert parse_period("2026K3") == date(2026, 7, 1)
    for wrong in ("2026", "2026K5", "2026M13"):
        with pytest.raises(ScbError):
            parse_period(wrong)


def test_an_empty_month_is_skipped_never_zero():
    got = parse_series(table(["2026M09", "2026M10", "2026M11"], [10.0, None, 12.0]))
    assert got == [(date(2026, 9, 1), 10.0), (date(2026, 11, 1), 12.0)]


@pytest.mark.parametrize(
    "body",
    [
        {},
        table(["2026M09", "2026M10"], [1.0, 2.0, 3.0, 4.0], [2, 1, 2]),  # two series
        table(["2026M09", "2026M10"], [1.0]),
        table(["2026M09"], [None]),
    ],
)
def test_a_reply_that_is_not_one_series_is_an_error(body):
    with pytest.raises(ScbError):
        parse_series(body)


def test_loans_are_stored_in_kronor_under_their_producer(db_session):  # noqa: F811
    asked = []

    def reply(request: httpx.Request) -> httpx.Response:
        asked.append(dict(request.url.params))
        return httpx.Response(200, json=table(["2026M09", "2026M10"], [100.0, 101.0]))

    client = ScbClient(transport=httpx.MockTransport(reply), sleep=lambda _s: None)
    [result] = ingest_scb(client, db_session, ["SCB_BUSINESS_LOANS"], today=date(2026, 12, 29))
    assert result.error is None and result.rows == 2
    assert asked[0]["valueCodes[Motpartssektor]"] == "5" and asked[0]["valueCodes[Tid]"] == "*"
    stored = MacroStore(db_session).get_series("SCB_BUSINESS_LOANS")
    assert stored.source_name == SCB_PUBLISHER and stored.country == "SE"


@pytest.mark.parametrize("unit", ["Weeks", "Days"])
def test_a_spell_of_unemployment_is_read_as_a_length_of_time(unit):
    assert classify(unit, "SE").kind == "other"
