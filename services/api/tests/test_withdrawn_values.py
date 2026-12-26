"""FRED took published prices back; QuFin keeps them only where the producer still has them, and any
new case is reported (rules 12, 16, 40, 44)."""

from datetime import date, timedelta

from app.data.macro_catalog import BY_ID
from app.data.withdrawn_values import ACCEPTED, KEPT
from app.jobs.ingest_fred import keep_withdrawn
from app.stores.macro import OPEN_END, MacroStore, SeriesMeta, Vintage
from tests.test_macro_api import db_session  # noqa: F401  (shared fixture)

DAY, SEEN = date(1997, 6, 9), date(2000, 2, 9)
ON = KEPT["DHHNGSP"].on
EVE = ON - timedelta(days=1)
PRICE = Vintage(DAY, SEEN, EVE, 2.19)
BLANK = Vintage(DAY, ON, OPEN_END, None)


def test_a_withdrawn_price_stands_as_fred_last_gave_it():
    assert keep_withdrawn("DHHNGSP", [PRICE, BLANK]) == [Vintage(DAY, SEEN, OPEN_END, 2.19)]


def test_a_value_fred_shows_again_is_used():
    again = [
        PRICE,
        Vintage(DAY, ON, date(2027, 1, 31), None),
        Vintage(DAY, date(2027, 2, 1), OPEN_END, 2.2),
    ]
    assert keep_withdrawn("DHHNGSP", again) == again


def test_only_the_checked_withdrawal_is_undone():
    holiday = [Vintage(DAY, SEEN, OPEN_END, None)]  # never had a value
    later = [
        Vintage(DAY, SEEN, date(2027, 1, 31), 2.19),
        Vintage(DAY, date(2027, 2, 1), OPEN_END, None),
    ]
    assert keep_withdrawn("DHHNGSP", holiday) == holiday
    assert keep_withdrawn("DHHNGSP", later) == later  # another date: not looked at yet
    assert keep_withdrawn("DEXSFUS", [PRICE, BLANK]) == [PRICE, BLANK]


def test_a_series_starts_at_its_first_value(db_session):  # noqa: F811
    entry = BY_ID["PCEC96"]
    meta = SeriesMeta(
        id=entry.id,
        source=entry.source,
        title="Real spending",
        units="Billions of Chained 2017 Dollars",
        frequency="Monthly",
        seasonal_adjustment="Seasonally Adjusted Annual Rate",
        country=entry.country,
        dimension=entry.dimension,
        last_updated=None,
    )
    store = MacroStore(db_session)
    known = date(2026, 12, 1)
    rows = [(date(2006, 12, 1), None), (date(2007, 1, 1), 1.0), (date(2007, 2, 1), 2.0)]
    store.replace_series(meta, [Vintage(p, known, OPEN_END, v) for p, v in rows])
    [stored] = store.list_series()
    assert (stored.first_period, stored.last_period) == (date(2007, 1, 1), date(2007, 2, 1))


def test_every_case_is_decided_once_with_evidence():
    assert not set(KEPT) & set(ACCEPTED)
    assert set(KEPT) | set(ACCEPTED) <= set(BY_ID)
    assert all(
        len(text) > 40 for text in (*ACCEPTED.values(), *(w.evidence for w in KEPT.values()))
    )
