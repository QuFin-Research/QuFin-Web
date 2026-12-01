"""Rule 16: a series a country reads from another is an alias, never stored twice.

The euro area's members share the ECB's policy rate. It is stored once, for the euro area; each
member reads it through an alias from its euro adoption date.
"""

# Fixtures imported from test_macro_api are used by name, which ruff reads as redefinition.
# ruff: noqa: F811

from datetime import date, timedelta

from sqlalchemy import func, select

from app.data.aliases import ALIAS_BY_ID, ALIASES, EURO_ADOPTION, EURO_AREA_POLICY_RATE
from app.data.indicator_concepts import SERIES_CONCEPTS
from app.data.macro_catalog import BY_ID
from app.jobs import coverage_matrix
from app.stores.macro import OPEN_END, MacroSeriesRow, MacroStore, SeriesMeta, Vintage
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

TODAY = date(2026, 11, 20)


def months(first: date, count: int) -> list[date]:
    return [
        date(first.year + (first.month - 1 + i) // 12, (first.month - 1 + i) % 12 + 1, 1)
        for i in range(count)
    ]


def store_the_euro_area_rate(session, first=date(1998, 1, 1), count=346):
    """The ECB rate as it is stored for the euro area (a monthly stand-in for the daily one)."""
    MacroStore(session).replace_series(
        SeriesMeta(
            id=EURO_AREA_POLICY_RATE,
            source="ecb",
            title="Deposit facility - Level",
            units="Percent per annum",
            frequency="Monthly",
            seasonal_adjustment="Not Seasonally Adjusted",
            country="EA",
            dimension="policy",
            last_updated=None,
            cycle="lagging",
        ),
        [
            Vintage(p, p + timedelta(days=1), OPEN_END, 1.0 + i * 0.01)
            for i, p in enumerate(months(first, count))
        ],
    )
    session.commit()


def test_the_alias_table_names_every_euro_member_once_and_a_stored_catalog_target():
    assert len(ALIASES) == len(EURO_ADOPTION) == 21 == len({a.country for a in ALIASES})
    for alias in ALIASES:
        assert alias.id.startswith("ALIAS_POLICY_") and alias.concept == "policy_rate"
        assert alias.target in BY_ID and alias.id not in BY_ID  # read, never in the catalog
        assert SERIES_CONCEPTS[(alias.country, alias.id)] == "policy_rate"
    # a country has one series per concept (rule 16): no member also holds a series of its own
    own = [
        (country, sid)
        for (country, sid), concept in SERIES_CONCEPTS.items()
        if concept == "policy_rate" and country in EURO_ADOPTION and sid not in ALIAS_BY_ID
    ]
    assert own == [], f"a euro member holds a policy rate besides its alias: {own}"
    assert ALIAS_BY_ID["ALIAS_POLICY_DE"].effective_from == date(1999, 1, 1)
    assert ALIAS_BY_ID["ALIAS_POLICY_HR"].effective_from == date(2023, 1, 1)


def test_an_alias_is_listed_only_when_asked_for_and_stores_nothing(db_session):
    store_the_euro_area_rate(db_session)
    store = MacroStore(db_session)
    assert [s.meta.id for s in store.list_series()] == [EURO_AREA_POLICY_RATE]  # maintenance view
    listed = {s.meta.id: s for s in store.list_series(aliases=True)}
    assert set(listed) == {EURO_AREA_POLICY_RATE, *ALIAS_BY_ID}
    de = listed["ALIAS_POLICY_DE"]
    assert de.meta.country == "DE" and de.meta.source == "ecb" and de.meta.canonical_code is None
    assert (
        "euro area" in de.meta.title and de.last_period == listed[EURO_AREA_POLICY_RATE].last_period
    )
    assert db_session.scalar(select(func.count()).select_from(MacroSeriesRow)) == 1  # not stored


def test_an_alias_reads_its_target_from_the_adoption_date_and_not_before(db_session):
    store_the_euro_area_rate(db_session)
    store = MacroStore(db_session)
    target = {v.period: v.value for v in store.as_of(EURO_AREA_POLICY_RATE)}
    for series_id, first in (
        ("ALIAS_POLICY_DE", date(1999, 1, 1)),
        ("ALIAS_POLICY_HR", date(2023, 1, 1)),
    ):
        read = store.as_of(series_id)
        assert read and min(v.period for v in read) == first
        assert all(v.value == target[v.period] for v in read)  # the same values: one source
    # an explicit earlier start does not reach behind the adoption date
    assert min(v.period for v in store.as_of("ALIAS_POLICY_HR", start=date(2000, 1, 1))) == date(
        2023, 1, 1
    )
    assert store.revisions("ALIAS_POLICY_HR", date(2022, 12, 1)) == []
    assert store.revisions("ALIAS_POLICY_HR", date(2023, 1, 1))
    assert store.get_series("ALIAS_POLICY_HR").country == "HR"
    assert store.lifecycle_of("ALIAS_POLICY_HR") == "live"
    assert store.last_period("ALIAS_POLICY_HR") == store.last_period(EURO_AREA_POLICY_RATE)


def test_an_alias_needs_a_live_target(db_session):
    store = MacroStore(db_session)
    assert store.list_series(aliases=True) == []
    assert store.get_series("ALIAS_POLICY_DE") is None
    assert store.lifecycle_of("ALIAS_POLICY_DE") is None


def test_the_coverage_matrix_counts_a_member_as_holding_the_indicator(db_session):
    store_the_euro_area_rate(db_session)
    cells = {(c.concept_key, c.iso3): c for c in coverage_matrix.build(db_session, TODAY)}
    de = cells[("policy_rate", "DEU")]
    assert de.series_id == "ALIAS_POLICY_DE"
    # a member is as fresh as the series it reads: no "review" for a missing unit declaration
    assert de.status == cells[("policy_rate", "EMU")].status
    assert cells[("policy_rate", "HRV")].first_period == "2023-01-01"
    assert cells[("policy_rate", "ALB")].status == "GAP"  # not a euro member: no alias


def test_the_api_serves_an_alias_like_a_series(db_session, client):
    store_the_euro_area_rate(db_session)
    body = client.get("/v1/macro/series/ALIAS_POLICY_HR").json()
    assert body["series"]["country"] == "HR" and body["series"]["concept"] == "policy_rate"
    assert body["observations"][0]["period"] == "2023-01-01"
    listed = {s["id"]: s for s in client.get("/v1/macro/series").json()}
    assert "ALIAS_POLICY_DE" in listed and listed["ALIAS_POLICY_DE"]["country"] == "DE"
