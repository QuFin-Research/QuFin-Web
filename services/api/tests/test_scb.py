from datetime import date

import httpx
import pytest

from app.connectors.scb import ScbClient, ScbError, parse_period, parse_series
from app.data.se_ids import SCB_PUBLISHER, SE_BY_ID, SE_EARLIER
from app.domain.units import classify
from app.jobs.ingest_national import ingest_scb, swedish_observations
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


def test_swedish_retail_sales_continue_in_the_older_table():
    class Tables:
        def series(self, table, _select, start):
            years = {"TAB929": {1990: 100.0, 1991: 110.0}, "TAB3948": {1991: now, 1992: 70.0}}
            return [(date(y, 1, 1), v) for y, v in years[table].items() if y >= start.year]

    spec, factor = SE_BY_ID["SCB_RETAIL_SALES"], SE_EARLIER["SCB_RETAIL_SALES"][2]
    now = 110.0 * factor
    got = swedish_observations(Tables(), spec, date(1990, 1, 1))
    assert [v for _, v in got] == [pytest.approx(100.0 * factor), now, 70.0]
    now *= 1.2  # a new base year
    with pytest.raises(ScbError, match="no longer fits"):
        swedish_observations(Tables(), spec, date(1990, 1, 1))
