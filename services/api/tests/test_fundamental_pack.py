"""Fundamental packs compare only like with like and say what is not held (rules 8, 11, 23)."""

from datetime import date
from types import SimpleNamespace

import pytest

from app.jobs import analyst_pack as ap
from app.jobs import fundamental_pack as fp
from app.jobs.coverage_matrix import build
from tests.test_macro_api import db_session, ingested  # noqa: F401  (shared fixtures)

LAST = date(2026, 4, 1)


class Store:
    """Series by id: (publisher, units, frequency, {period: value})."""

    def __init__(self, series):
        self.series = series

    def get_series(self, series_id):
        publisher, units, frequency, _ = self.series[series_id]
        return SimpleNamespace(
            publisher=publisher,
            source="x",
            units=units,
            frequency=frequency,
            seasonal_adjustment="NSA",
        )

    def as_of(self, series_id, as_of=None, start=None, end=None):
        return [
            SimpleNamespace(period=p, value=v)
            for p, v in self.series[series_id][3].items()
            if (start is None or p >= start) and (end is None or p <= end)
        ]


def cell(iso3, series_id, concept="unemployment_rate"):
    return SimpleNamespace(
        through="", concept_key=concept, iso3=iso3, series_id=series_id, status="HAVE"
    )


def peers(**changed):
    series = {f"S{n}": ("OECD", "Percent", "Monthly", {LAST: float(n)}) for n in range(9)}
    series.update(changed)
    return Store(series), [cell(f"C{n:02d}", f"S{n}") for n in range(9)]


def test_a_place_is_among_the_same_definition_only():
    store, cells = peers()
    found = fp.place(store, cells[8], cells)
    assert (found.rank, found.of, found.median) == (1, 9, 4.0)
    store, cells = peers(S0=("National office", "Percent", "Monthly", {LAST: 50.0}))
    assert (fp.place(store, cells[8], cells).rank, fp.place(store, cells[8], cells).of) == (1, 8)


def test_a_value_of_another_period_is_not_compared():
    store, cells = peers(S0=("OECD", "Percent", "Monthly", {date(2026, 3, 1): 50.0}))
    assert fp.place(store, cells[8], cells).of == 8


def test_too_few_peers_or_the_euro_area_give_no_place():
    store, cells = peers()
    assert fp.place(store, cells[8], cells[2:]) is None
    assert fp.place(store, cell("EMU", "S8"), cells) is None


def test_the_same_period_of_earlier_years_shows_what_is_missing():
    points = {date(2026, 4, 1): 3.0, date(2024, 4, 1): 1.0, date(2025, 1, 1): 9.0}
    assert fp.same_period(points, LAST, 2) == [(2024, "1"), (2025, "none"), (2026, "3")]


def cover(units="Millions of US dollars, exchange-rate converted", quarters=(7, 10, 1, 4)):
    days = [date(2025 if m > 4 else 2026, m, 1) for m in quarters]
    store = Store(
        {
            "R": ("IMF", "U.S. Dollars", "Monthly", {date(2026, 5, 1): 6e9}),
            "G": ("OECD", units, "Quarterly", dict.fromkeys(days, 1000.0)),
            "S": ("OECD", units, "Quarterly", dict.fromkeys(days, 500.0)),
        }
    )
    names = {"R": "fx_reserves", "G": "goods_imports", "S": "services_imports"}
    return fp.import_cover(store, {k: cell("XXX", i, k) for i, k in names.items()})


def test_import_cover_brings_both_sides_to_dollars():
    assert cover()[1] == "12.0 months"  # 6bn over (4 x 1.5bn) / 12


def test_import_cover_is_not_guessed():
    assert cover(units="Million euro") is None
    assert cover(quarters=(7, 10, 4)) is None  # a quarter is missing


def test_each_part_has_its_own_id_for_what_is_held():
    ids = [fp.held_id(name) for name, _ in fp.SECTIONS]
    assert len(set(ids)) == len(ids) and "HELD_PUBLIC_FINANCES" in ids


def test_every_indicator_asked_for_is_one_qufin_knows(db_session):  # noqa: F811
    known = {c.concept_key for c in build(db_session, LAST)}
    assert {k for _, keys in fp.SECTIONS for k in keys} <= known
    assert set(fp.RANKED) <= known


def test_an_economy_without_data_gets_no_figures(db_session, ingested):  # noqa: F811
    text = fp.fundamental_pack(db_session, ap.find_country("JPN"), LAST)
    assert "0 of " in text and f"## Public finances\n\n{ap.NOT_HELD}." in text
    assert "Not worked out" in text


@pytest.mark.parametrize(
    ("units", "expected"),
    [
        ("U.S. Dollars", 1.0),
        ("Millions of Dollars", 1e6),
        ("Million euro", None),
        ("Millions of national currency", None),
    ],
)
def test_only_plain_dollars_are_read_as_dollars(units, expected):
    assert fp.in_dollars(units) == expected
