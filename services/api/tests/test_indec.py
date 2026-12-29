"""INDEC (Argentina) connector and ingest: parsing, asking, dating and the served series."""

# Fixtures imported from test_macro_api are used by name, which ruff reads as redefinition.
# ruff: noqa: F811

from datetime import date

import httpx
import pytest

from app.connectors.indec import IndecClient, IndecError, parse
from app.data.ar_ids import AR_SERIES, INDEC_PUBLISHER
from app.data.credits import CREDITS
from app.data.licences import licence_reason
from app.data.macro_catalog import BY_ID
from app.data.release_times import release_day
from app.domain.units import classify
from app.jobs import probe
from app.jobs.ingest_national import ingest_indec
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

CODE = AR_SERIES[0].code


def body(*rows, code=CODE, frequency="quarter"):
    return {"data": list(rows), "meta": [{"frequency": frequency}, {"field": {"id": code}}]}


def client_for(answer):
    return IndecClient(
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, json=answer)),
        sleep=lambda _s: None,
    )


def test_quarters_are_read_oldest_first_and_blanks_are_skipped():
    answer = body(["2026-04-01", 2.5], ["2026-01-01", 2], ["2026-07-01", None])
    assert parse(answer, CODE) == [(date(2026, 1, 1), 2.0), (date(2026, 4, 1), 2.5)]


@pytest.mark.parametrize(
    "answer",
    [
        {},
        body(),
        body(["2026-04-01", 1], code="3.1_OGP_D_2004_A_17"),  # another series
        body(["2026-04-01", 1], frequency="year"),
        body(["2026-04-01", 1], ["2026-04-01", 2]),
        body(["2026-04-01", "n/a"]),
        body(["2T 2026", 1]),
    ],
)
def test_an_unexpected_answer_stops_the_load(answer):
    with pytest.raises(IndecError):
        parse(answer, CODE)


def test_a_wrong_series_id_is_never_sent():
    with pytest.raises(IndecError, match="Not a valid"):
        client_for(body()).series("a&b=1", date(1990, 1, 1))


def test_gdp_is_stored_with_its_publisher_and_a_late_release_date(db_session, monkeypatch):
    monkeypatch.setattr("app.domain.admission.needs_record", lambda _sid: False)
    answer = body(["2026-01-01", 752422.5], ["2026-04-01", 747969.9])
    [done, bad] = ingest_indec(
        client_for(answer), db_session, ["INDEC_REAL_GDP", "X"], today=date(2026, 12, 30)
    )
    assert (done.error, done.rows) == (None, 2) and bad.error
    store = MacroStore(db_session)
    meta = store.get_series("INDEC_REAL_GDP")
    assert (meta.country, meta.source_name) == ("AR", INDEC_PUBLISHER)
    assert [o.value for o in store.as_of("INDEC_REAL_GDP")] == [752422.5, 747969.9]
    # INDEC published the second quarter of 2026 on 17 September 2026.
    assert release_day("INDEC_REAL_GDP", "indec", date(2026, 4, 1)) == date(2026, 9, 28)


def test_the_series_describes_itself():
    [s] = AR_SERIES
    assert probe.source_of(s.id) == "indec" == BY_ID[s.id].source
    unit = classify(s.units, "AR", "indec")
    assert (unit.kind, unit.currency) == ("amount_currency", "ARS")
    assert licence_reason(s.id, INDEC_PUBLISHER, None) is None and INDEC_PUBLISHER in CREDITS
