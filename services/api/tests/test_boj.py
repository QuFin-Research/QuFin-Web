"""The Bank of Japan's own series: producer prices without the consumption tax."""

from datetime import date

import httpx

from app.connectors.boj import BojClient
from app.data.boj_ids import BOJ_BY_ID, BOJ_SERIES, boj_release
from app.data.credits import short_name
from app.data.indicator_concepts import SERIES_CONCEPTS
from app.data.licences import licence_reason
from app.data.release_clocks import clock_for
from app.data.release_times import release_day
from app.domain.units import classify
from app.jobs.ingest_boj import boj_observations, ingest
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)


def answer(code: str) -> dict:
    values = {"SURVEY_DATES": [198912, 202610, 202611], "VALUES": [90.0, 137.2, 138]}
    return {"RESULTSET": [{"SERIES_CODE": code, "FREQUENCY": "MONTHLY", "VALUES": values}]}


def test_prices_are_asked_from_their_own_database_and_stored_from_1990(db_session):  # noqa: F811
    asked = []

    def reply(request: httpx.Request) -> httpx.Response:
        asked.append(dict(request.url.params))
        return httpx.Response(200, json=answer(asked[-1]["code"]))

    client = BojClient(transport=httpx.MockTransport(reply), sleep=lambda _s: None)
    [result] = ingest(client, db_session, ["BOJ_PPI"], today=date(2026, 12, 29))
    assert result.error is None and result.rows == 2  # December 1989 is before the scope
    assert (asked[0]["db"], asked[0]["code"]) == ("PR01", "PRCG20_1200000000")
    meta = MacroStore(db_session).get_series("BOJ_PPI")
    assert meta is not None and meta.source_name == "Bank of Japan"
    [other] = ingest(client, db_session, ["MOF_JGB_10Y"])
    assert other.error == "not a Bank of Japan series"


def test_a_month_is_dated_late_never_early():
    assert boj_release(date(2026, 11, 1)) == date(2026, 12, 16)  # came out on 10 December
    assert boj_release(date(2026, 12, 1)) == date(2027, 1, 18)  # due on 14 January; 16th: Saturday
    assert release_day("BOJ_PPI", "boj", date(2026, 12, 1)) == date(2027, 1, 18)  # the calendar


def test_every_series_has_a_concept_a_unit_a_clock_and_the_licence_tag():
    for s in BOJ_SERIES:
        assert SERIES_CONCEPTS[("JP", s.id)] == s.concept
        assert classify(s.units, s.id).kind == s.unit_kind
        assert clock_for("boj", s.release_name) is not None
        assert "blocks commercial copying" in (licence_reason(s.id, "Bank of Japan", None) or "")
    assert short_name("Bank of Japan") == "BoJ"


def test_adjusted_money_is_continued_backwards_and_the_banks_own_months_win(db_session):  # noqa: F811
    values = {"SURVEY_DATES": [200304, 200305], "VALUES": [10127684, 10182706]}
    body = answer("MAM1XEM3M3MO")
    body["RESULTSET"][0]["VALUES"] = values
    transport = httpx.MockTransport(lambda _r: httpx.Response(200, json=body))
    client = BojClient(transport=transport, sleep=lambda _s: None)
    held = boj_observations(client, BOJ_BY_ID["BOJ_M3_SA"], date(1990, 1, 1))
    months = [p for p, _ in held]
    assert months[0] == date(1990, 1, 1) and months[-1] == date(2003, 5, 1)
    assert len(months) == len(set(months)) == 161 and dict(held)[date(2003, 4, 1)] == 10127684
    assert dict(held)[date(2003, 3, 1)] == 10133424.0  # the join shows no step
    assert release_day("BOJ_M3_SA", "boj", date(2026, 10, 1)) == date(2026, 12, 16)
