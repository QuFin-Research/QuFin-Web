from datetime import date

import httpx
import pytest

from app.connectors.datagovmy import DataGovMyClient, DataGovMyError, parse_records
from app.data.my_ids import MY_PUBLISHER, MY_SERIES
from app.jobs.ingest_national import ingest_datagovmy
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

ROWS = [
    {"date": "2026-10-01", "index": 132.2, "series": "abs"},
    {"date": "2026-09-01", "index": 131.0, "series": "abs"},
    {"date": "2026-10-01", "index": 13.4, "series": "growth_yoy"},
    {"date": "2026-11-01", "index": None, "series": "abs"},
]


def test_only_the_chosen_rows_are_read_and_an_empty_month_is_skipped():
    got = parse_records(ROWS, "index", (("series", "abs"),))
    assert got == [(date(2026, 9, 1), 131.0), (date(2026, 10, 1), 132.2)]


def test_two_values_for_a_month_are_refused_never_mixed():
    with pytest.raises(DataGovMyError, match="two values"):
        parse_records(ROWS, "index", ())


@pytest.mark.parametrize("body", [{"message": "no"}, [], [{"date": "x", "index": 1}]])
def test_a_reply_without_months_is_an_error(body):
    with pytest.raises(DataGovMyError):
        parse_records(body, "index", ())


def test_a_table_is_asked_for_once_and_stored_under_its_producer(db_session):  # noqa: F811
    calls = []

    def reply(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.params["id"])
        return httpx.Response(200, json=ROWS)

    client = DataGovMyClient(transport=httpx.MockTransport(reply), sleep=lambda _s: None)
    first = client.series("ppi", "index", (("series", "abs"),), date(1990, 1, 1))
    assert len(first) == 2
    [result] = ingest_datagovmy(client, db_session, ["DOSM_PPI"], today=date(2026, 12, 29))
    assert result.error is None and calls == ["ppi"]
    stored = MacroStore(db_session).get_series("DOSM_PPI")
    assert stored.source_name == MY_PUBLISHER and stored.country == "MY"


def test_every_series_has_its_own_table_field_and_release():
    assert len({(s.table, s.field, s.where) for s in MY_SERIES}) == len(MY_SERIES)
    assert all(s.release[0] >= 1 for s in MY_SERIES)
