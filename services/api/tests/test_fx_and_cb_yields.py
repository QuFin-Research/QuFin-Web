"""Exchange rates beyond the majors, and the Riksbank and Bundesbank two-year yields."""

# ruff: noqa: F811

from datetime import date

import httpx
import pytest

from app.connectors.bundesbank import BundesbankClient, BundesbankError
from app.connectors.riksbank import RiksbankClient, RiksbankError
from app.data.cb_yield_ids import CB_YIELD_BY_ID
from app.data.fx_ids import FX_RATES
from app.data.indicator_concepts import SERIES_CONCEPTS
from app.data.licences import licence_reason
from app.data.macro_catalog import BY_ID
from app.data.series_units import SERIES_UNITS
from app.data.taxonomy import pillar_for
from app.domain.currency import FX_SERIES
from app.domain.units import classify
from app.jobs import ingest_cb_yields
from app.jobs.probe import probe
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

KEY = CB_YIELD_BY_ID["BBK_YIELD_2Y"].code
TABLE = (
    f'"",{KEY.replace("/", ".")},{KEY.replace("/", ".")}_FLAGS\n'
    "unit,Prozent,\n"
    "2026-12-22,3.06,\n"
    "2026-12-23,3.07,\n"
    "2026-12-24,.,No value available\n"
)
ROWS = [
    {"date": "2026-12-22", "value": 2.7},
    {"date": "2026-12-23", "value": 2.678},
    {"date": "2026-12-24", "value": None},
]


def bundesbank(text=TABLE):
    handler = httpx.MockTransport(lambda _r: httpx.Response(200, text=text))
    return BundesbankClient(transport=handler, sleep=lambda _s: None)


def riksbank(rows=ROWS):
    handler = httpx.MockTransport(lambda _r: httpx.Response(200, json=rows))
    return RiksbankClient(transport=handler, sleep=lambda _s: None)


def test_every_rate_is_quoted_per_dollar_under_its_own_concept_and_not_scored():
    names = {
        "SEK": "Swedish Kronor", "NOK": "Norwegian Kroner", "DKK": "Danish Kroner",
        "CNY": "Chinese Yuan Renminbi", "INR": "Indian Rupees", "MXN": "Mexican Pesos",
        "BRL": "Brazilian Reals", "ZAR": "South African Rand", "KRW": "South Korean Won",
        "HKD": "Hong Kong Dollars", "SGD": "Singapore Dollars", "MYR": "Malaysian Ringgit",
    }  # fmt: skip
    assert {f.currency for f in FX_RATES} == set(names)
    for f in FX_RATES:
        unit = classify(f"{names[f.currency]} to One U.S. Dollar", "US", "fred")
        assert (unit.kind, unit.currency) == SERIES_UNITS[f.id] == ("price_per_unit", f.currency)
        assert BY_ID[f.id].market and pillar_for("US", f.id) == "MARKETS"
        assert SERIES_CONCEPTS[("US", f.id)] == f"fx_usd{f.currency.lower()}"
        assert FX_SERIES[f.currency] == (f.id, True)  # units of the currency per dollar


def test_a_day_without_a_value_is_skipped_and_never_zero():
    start, today = date(1990, 1, 1), date(2026, 12, 26)
    assert bundesbank().series(KEY, start, today)[-1] == (date(2026, 12, 23), 3.07)
    assert riksbank().series("SEGVB2YC", start, today)[-1] == (date(2026, 12, 23), 2.678)


def test_another_table_or_an_empty_answer_is_an_error():
    start, today = date(1990, 1, 1), date(2026, 12, 26)
    with pytest.raises(BundesbankError):
        bundesbank(TABLE.replace("R02XX", "R10XX")).series(KEY, start, today)
    for rows in ([], {"message": "no"}, [{"date": "x", "value": 1}]):
        with pytest.raises(RiksbankError):
            riksbank(rows).series("SEGVB2YC", start, today)


@pytest.mark.parametrize(
    ("client", "series_id", "country", "last"),
    [(riksbank, "RIKSBANK_GVB_2Y", "SE", 2.678), (bundesbank, "BBK_YIELD_2Y", "DE", 3.07)],
)
def test_the_two_year_yield_is_stored_daily_and_the_probe_reads_the_same(
    db_session, client, series_id, country, last
):
    [result] = ingest_cb_yields.ingest(client(), db_session, [series_id], today=date(2026, 12, 26))
    assert result.error is None and result.rows == 2
    store = MacroStore(db_session)
    meta = store.get_series(series_id)
    assert (meta.country, meta.frequency) == (country, "Daily")
    assert store.as_of(series_id)[-1].value == last
    assert SERIES_CONCEPTS[(country, series_id)] == "yield_2y"
    assert probe(series_id, client()).last == date(2026, 12, 23)


def test_a_series_of_another_bank_is_refused(db_session):
    [result] = ingest_cb_yields.ingest(riksbank(), db_session, ["BBK_YIELD_2Y"])
    assert result.error == "not a riksbank series"


def test_the_swedish_yield_carries_the_licence_tag_and_the_german_one_does_not():
    assert "Refinitiv" in (licence_reason("RIKSBANK_GVB_2Y", "Sveriges Riksbank", None) or "")
    assert licence_reason("BBK_YIELD_2Y", "Deutsche Bundesbank", None) is None


def test_a_stored_no_value_or_a_withdrawn_value_is_not_a_held_period(db_session):
    from app.connectors.fred import Vintage
    from app.jobs.intake_check import stored_periods
    from app.stores.macro import OPEN_END, SeriesMeta

    def v(day, start, end, value):
        return Vintage(date(1990, 1, day), start, end, value)

    first, changed = date(1990, 2, 1), date(2023, 8, 14)
    MacroStore(db_session).replace_series(
        SeriesMeta("DEXSFUS", "fred", "t", "u", "Daily", "NSA", "US", "markets", None),
        [
            v(2, first, OPEN_END, 2.5),
            v(3, first, OPEN_END, None),  # a holiday the source lists as no data
            v(4, first, date(2023, 8, 13), 2.6),  # withdrawn since
            v(4, changed, OPEN_END, None),
            v(5, first, OPEN_END, 2.7),
        ],
    )
    assert stored_periods(db_session, "DEXSFUS") == [date(1990, 1, 2), date(1990, 1, 5)]
