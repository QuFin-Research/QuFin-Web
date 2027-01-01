"""Rule 16, Replacing a series: same measure, fresher, fuller; then retired, never deleted."""

# ruff: noqa: F811

from datetime import date

from app.data.source_baseline import BASELINE
from app.domain.replacement import compare, replacement_problems, yearly_rate
from app.jobs import doctor
from app.jobs.ingest_fred import prune, replaced_series
from app.stores.macro import MacroSeriesRow, MacroStore, SeriesMeta
from tests.test_macro_api import db_session  # noqa: F401  (fixture)


def months(first_year, count, value=lambda i: 100 + i + (i % 7) / 3):
    return {date(first_year + i // 12, i % 12 + 1, 1): value(i) for i in range(count)}


OLD = months(2006, 60)
STATED = "Same measure, but the new one is seasonally adjusted."
NEW = months(1990, 16 * 12 + 62)  # from 1990, two months fresher


def aligned(change=lambda v: v):
    """NEW's dates with OLD's numbers, changed, in the shared months."""
    return NEW | {p: change(v) for p, v in OLD.items()}


def test_the_same_numbers_in_another_base_or_as_a_yearly_rate_are_the_same_series():
    assert compare(OLD, aligned()).kind == "equal"
    assert compare(OLD, aligned(lambda v: v * 0.7526)).kind == "constant factor"
    rate = {p: round(v, 1) for p, v in yearly_rate(NEW).items() if p >= date(2006, 1, 1)}
    assert compare(rate, NEW).kind == "12-month rate"


def test_matching_dates_with_other_numbers_are_not_the_same_series():
    other = aligned(lambda v: 200 - v)
    assert compare(OLD, other).kind == "different"
    assert any("not shown to be the same" in p for p in replacement_problems(OLD, other))
    assert replacement_problems(OLD, other, STATED) == []


def test_a_replacement_must_be_fresher_and_lose_nothing():
    assert replacement_problems(OLD, aligned()) == []
    not_fresher = {p: v for p, v in aligned().items() if p <= max(OLD)}
    assert any("not fresher" in p for p in replacement_problems(OLD, not_fresher))
    hole = {p: v for p, v in aligned().items() if p != date(2008, 5, 1)}
    assert any("less complete: 1 periods" in p for p in replacement_problems(OLD, hole))
    assert replacement_problems(OLD, {}) != []


def test_an_adjusted_version_may_end_level_but_not_earlier_or_lose_history():
    level = {p: v * 1.01 for p, v in OLD.items()}
    assert replacement_problems(OLD, level) != []
    assert replacement_problems(OLD, level, adjusted=True) == []
    behind = {p: v for p, v in level.items() if p < max(OLD)}
    assert any("not fresher" in p for p in replacement_problems(OLD, behind, adjusted=True))
    late = {p: v for p, v in level.items() if p >= date(2007, 1, 1)}
    assert any("less complete: 12" in p for p in replacement_problems(OLD, late, adjusted=True))


def test_a_later_start_passes_only_from_the_month_the_decision_names():
    late = {p: v for p, v in NEW.items() if p >= date(2007, 1, 1)}
    assert replacement_problems(OLD, late, STATED, starts=date(2007, 1, 1)) == []
    assert replacement_problems(OLD, late, STATED, starts=date(2006, 12, 1)) != []


def test_a_difference_is_stated_for_every_replacement_that_is_not_identical():
    stated = {b.series_id: b.difference for b in BASELINE if b.difference}
    assert set(stated) == {
        "SINGSTAT_CPI",
        "STATMD_CPI",
        "CBN_CPI",
        "CSD_CPI",
        "STATSNZ_REAL_GDP",
        "RBA_M3_SA",
        "BOJ_M3_SA",
        "SSB_M3_SA",
        "OECD_M3_SA_KOR",
    }


def store_one(session, series_id, code, lifecycle="live", adjustment="Not Seasonally Adjusted"):
    meta = SeriesMeta(
        id=series_id,
        source="imf",
        title="t",
        units="Percent",
        frequency="Monthly",
        seasonal_adjustment=adjustment,
        country="FR",
        dimension="inflation",
        last_updated=None,
    )
    store = MacroStore(session)
    store.record_latest(meta, [(date(2020, 1, 1), 1.0)], lambda p: p, date(2020, 3, 1))
    row = session.get(MacroSeriesRow, series_id)
    row.lifecycle, row.canonical_code = lifecycle, code
    session.commit()


def test_a_replaced_series_is_never_deleted_and_a_retired_one_raises_nothing(db_session):
    store_one(db_session, "OLD_CPI", "FRA.INFLATION.CONSUMER_PRICES.M.NSA")
    store_one(db_session, "GONE", "FRA.MONEY.MONEY_SUPPLY.M.NSA")
    store_one(db_session, "RETIRED_CPI", None, "retired")
    new_code = "FRA.INFLATION.CONSUMER_PRICES.M.SA"
    store_one(db_session, "ESTAT_HICP_FR", new_code, adjustment="Seasonally Adjusted")
    assert replaced_series(db_session) == {"OLD_CPI": "ESTAT_HICP_FR"}

    found = doctor.run(db_session, date(2026, 12, 24), quick=True).findings
    assert any(f.check == "replaced series" and f.subject == "OLD_CPI" for f in found)
    assert not any("RETIRED_CPI" in f.subject for f in found)

    assert prune(db_session) == ["GONE"]  # nothing replaced it
    assert db_session.get(MacroSeriesRow, "OLD_CPI") is not None
    assert db_session.get(MacroSeriesRow, "RETIRED_CPI") is not None
