"""Bank of Mexico: reading its figures, monthly amounts from yearly totals, and the eight series."""

from datetime import date

import httpx
import pytest

from app.connectors.banxico import (
    KEY_HEADER,
    BanxicoClient,
    BanxicoError,
    monthly_from_year_to_date,
    parse,
)
from app.data.banxico_ids import BANXICO_BY_ID, BANXICO_SERIES
from app.data.credits import CREDITS
from app.data.gap_ids import OECD_FLOW_BY_ID
from app.data.indicator_concepts import SERIES_CONCEPTS
from app.data.licences import licence_reason
from app.data.match_quality import match_of
from app.data.oecd_calendar import oecd_earnings_release
from app.data.release_times import release_day
from app.domain.units import classify
from app.jobs.ingest_banxico import ingest
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)


def body(code, *rows):
    return {
        "bmx": {"series": [{"idSerie": code, "datos": [{"fecha": f, "dato": d} for f, d in rows]}]}
    }


def client_for(answer, seen=None):
    def reply(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        return httpx.Response(200, json=answer)

    return BanxicoClient("test", transport=httpx.MockTransport(reply), sleep=lambda _s: None)


def test_dates_thousands_and_blanks_are_read():
    rows = parse(
        body("SG5", ("01/02/2026", "1,234.5"), ("01/01/2026", "7"), ("01/03/2026", "N/E")), "SG5"
    )
    assert rows == [(date(2026, 1, 1), 7.0), (date(2026, 2, 1), 1234.5)]


@pytest.mark.parametrize(
    "answer",
    [
        {},
        body("SG6", ("01/01/2026", "1")),
        body("SG5"),
        body("SG5", ("2026-01-01", "1")),
        body("SG5", ("01/01/2026", "1"), ("01/01/2026", "2")),
    ],
)
def test_an_unexpected_answer_is_refused(answer):
    with pytest.raises(BanxicoError):
        parse(answer, "SG5")


def test_a_running_total_becomes_monthly_amounts():
    total = [(date(2025, 12, 1), 90.0), (date(2026, 1, 1), 5.0), (date(2026, 2, 1), 12.0)]
    with pytest.raises(BanxicoError, match="missing"):
        monthly_from_year_to_date(total, "SG5")  # November 2025 is not there
    assert monthly_from_year_to_date(total[1:], "SG5") == [
        (date(2026, 1, 1), 5.0),
        (date(2026, 2, 1), 7.0),
    ]


def test_the_series_is_stored_and_the_token_stays_out_of_the_address(db_session):  # noqa: F811
    seen = []
    client = client_for(body("SG5", ("01/01/2026", "5"), ("01/02/2026", "12")), seen)
    [result] = ingest(client, db_session, ["BANXICO_DEBT_INTEREST"], today=date(2026, 12, 29))
    assert result.error is None and result.rows == 2
    held = MacroStore(db_session).as_of("BANXICO_DEBT_INTEREST")
    assert [v.value for v in held] == [5.0, 7.0]
    assert seen[0].headers[KEY_HEADER] == "test" and "test" not in str(seen[0].url)
    [other] = ingest(client, db_session, ["BOJ_PPI"])
    assert other.error == "not a Bank of Mexico series"


def test_dates_are_late_never_early():
    def day(sid, period):
        return release_day(sid, "banxico", period)

    assert day("BANXICO_CORE_CPI", date(2026, 11, 1)) == date(2026, 12, 14)  # the 12th: Saturday
    assert day("BANXICO_BUSINESS_LOANS", date(2026, 11, 1)) == date(2027, 1, 11)
    assert day("BANXICO_FACTORY_PAY", date(2026, 10, 1)) == date(2027, 1, 1)
    assert day("BANXICO_YIELD_2Y", date(2026, 12, 25)) == date(2026, 12, 28)


def test_every_series_is_registered():
    assert len(BANXICO_BY_ID) == len({s.code for s in BANXICO_SERIES}) == 8
    for s in BANXICO_SERIES:
        assert SERIES_CONCEPTS[("MX", s.id)] == s.concept
        assert classify(s.units, "MX", "banxico").kind == s.unit_kind
        assert s.publisher in CREDITS and licence_reason(s.id, None, s.publisher) is None


def test_the_older_pay_figures_are_a_row_of_their_own():
    spec = OECD_FLOW_BY_ID["OECD_HOURLY_PAY_MEX"]
    assert spec.concept != BANXICO_BY_ID["BANXICO_FACTORY_PAY"].concept
    assert match_of(spec.id).quality == "WEAK_PROXY"
    assert "OECD terms" in (licence_reason(spec.id, None, "OECD") or "")
    # September 2026 first appeared on 15 December; August on Monday 16 November.
    assert oecd_earnings_release(date(2026, 9, 1)) == date(2026, 12, 15)
    assert oecd_earnings_release(date(2026, 8, 1)) == date(2026, 11, 16)
    assert oecd_earnings_release(date(2026, 10, 1)) == date(2027, 1, 15)
