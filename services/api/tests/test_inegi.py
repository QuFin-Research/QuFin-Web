"""INEGI connector and ingest: parsing, the key staying private, dating and the older join."""

# Fixtures imported from test_macro_api are used by name, which ruff reads as redefinition.
# ruff: noqa: F811

import logging
from datetime import date

import httpx
import pytest

from app.connectors.inegi import InegiClient, InegiError, parse
from app.data.credits import CREDITS
from app.data.indicator_concepts import SERIES_CONCEPTS
from app.data.inegi_ids import INEGI_BY_ID, INEGI_SERIES
from app.data.licences import licence_reason
from app.data.macro_catalog import BY_ID
from app.data.match_quality import match_of
from app.data.release_times import release_day
from app.domain.units import classify
from app.jobs import probe
from app.jobs.ingest_inegi import ingest
from app.jobs.older_history import OLDER_COPIES
from app.stores.macro import MacroStore
from app.stores.raw_zone import RawZone
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

KEY = "11111111-2222-3333-4444-555555555555"
START = date(1990, 1, 1)


def row(period, value, area="0"):
    return {"TIME_PERIOD": period, "OBS_VALUE": value, "COBER_GEO": area}


def body(code, *rows, freq="8"):
    return {"Series": [{"INDICADOR": code, "FREQ": freq, "OBSERVATIONS": list(rows)}]}


def client_for(handler, **kwargs):
    return InegiClient(KEY, transport=httpx.MockTransport(handler), sleep=lambda _s: None, **kwargs)


def test_months_are_read_oldest_first_and_blanks_are_skipped():
    answer = body("1", row("2026/11", "143.5"), row("2026/10", ""), row("2026/09", "141.25"))
    assert parse(answer, "1") == [(date(2026, 9, 1), 141.25), (date(2026, 11, 1), 143.5)]


@pytest.mark.parametrize(
    "answer",
    [
        {},
        body("2", row("2026/11", "1")),  # another indicator than the one asked for
        body("1"),
        body("1", row("2026/11", "1"), freq="6"),
        body("1", row("2026/11", "1"), row("2026/11", "2")),
        body("1", row("2026/11", "1", "09")),  # one state, not the country
        body("1", row("2026", "1")),
        body("1", row("2026/11", "N/D")),
    ],
)
def test_an_unexpected_answer_stops_the_load(answer):
    with pytest.raises(InegiError):
        parse(answer, "1")


def test_the_key_never_reaches_an_error_the_log_or_the_raw_files(tmp_path, caplog):
    def refuse(request):
        return httpx.Response(403, text=f"no access to {request.url}")

    caplog.set_level(logging.DEBUG)
    logging.getLogger("httpx").setLevel(logging.DEBUG)
    try:
        client = client_for(refuse)
        with pytest.raises(InegiError) as refused:
            client.series("910492", START)
        with pytest.raises(InegiError, match="not asking again"):
            client.series("910492", START)

        def broken(_request):
            raise httpx.ConnectError(f"cannot reach .../{KEY}")

        with pytest.raises(InegiError) as failed:
            client_for(broken).series("910492", START)

        good = client_for(
            lambda _r: httpx.Response(200, json=body("910492", row("2026/11", "1"))),
            raw=RawZone(tmp_path),
        )
        good.series("910492", START)
        our_log = "".join(r.getMessage() for r in caplog.records if r.name.startswith("httpx"))
    finally:
        logging.getLogger("httpx").setLevel(logging.WARNING)
    files = [p for p in tmp_path.rglob("*") if p.is_file()]
    assert files and not any(KEY in str(p) or KEY.encode() in p.read_bytes() for p in files)
    for text in (str(refused.value), str(failed.value), our_log):
        assert KEY not in text


def test_older_factory_prices_are_joined_before_inegis_first_month(db_session, monkeypatch):
    monkeypatch.setattr("app.domain.admission.needs_record", lambda _sid: False)
    answer = body("910503", row("1994/02", "15.1"), row("1994/01", "15.0"))
    [done, bad] = ingest(
        client_for(lambda _r: httpx.Response(200, json=answer)),
        db_session,
        ["INEGI_PPI_MANUFACTURING", "X"],
        today=date(1994, 5, 1),
        older=lambda _sid, _start: [(date(1993, 12, 1), 14.9)],
    )
    assert (done.error, done.rows) == (None, 3) and bad.error
    held = MacroStore(db_session).as_of("INEGI_PPI_MANUFACTURING")
    assert [o.value for o in held] == [14.9, 15.0, 15.1]
    assert OLDER_COPIES["INEGI_PPI_MANUFACTURING"].before == date(1994, 1, 1)


def test_releases_are_dated_after_inegis_usual_day():
    # November's prices came out on 9 December 2026 and October's trade on 17 December 2026.
    assert release_day("INEGI_PPI", "inegi", date(2026, 11, 1)) == date(2026, 12, 14)
    assert release_day("INEGI_WHOLESALE_REVENUE", "inegi", date(2026, 10, 1)) == date(2026, 12, 24)


def test_every_series_describes_itself_and_real_revenue_does_not_fill_a_nominal_gap():
    assert len({s.code for s in INEGI_SERIES}) == len(INEGI_BY_ID) == 4
    held = {c for (country, sid), c in SERIES_CONCEPTS.items() if country == "MX" and sid in BY_ID}
    for s in INEGI_SERIES:
        assert probe.source_of(s.id) == "inegi" == BY_ID[s.id].source
        assert classify(s.units, "MX", "inegi").kind == "index"
        assert licence_reason(s.id, "INEGI", None) is None  # free with credit
    assert "INEGI" in CREDITS
    assert not held & {"wholesale_sales", "auto_dealer_sales"}
    assert match_of("INEGI_WHOLESALE_REVENUE").quality == "WEAK_PROXY"
