"""Euro area balance of payments (ECB BPS): keys, catalog wiring and release dates."""

from datetime import date

from app.data.cycle_classification import QUFIN_CYCLE
from app.data.ecb_bop_ids import ECB_BOP, ECB_BOP_BY_ID
from app.data.ecb_calendar import bop_release, bop_stock_release
from app.data.indicator_concepts import SERIES_CONCEPTS
from app.data.macro_catalog import BY_ID
from app.data.series_units import SERIES_UNITS
from app.jobs.ingest_ecb import SERIES


def test_thirteen_series_with_unique_ids_one_concept_each():
    assert len(ECB_BOP) == 13 and len(ECB_BOP_BY_ID) == 13
    assert len({s.concept for s in ECB_BOP}) == 13  # no concept twice for the euro area (rule 16)


def test_every_series_is_wired_into_catalog_concepts_units_cycle_and_ingest():
    for s in ECB_BOP:
        assert s.id.startswith("BPS.") and ".I10." in s.id  # the 21-member euro area
        entry = BY_ID[s.id]
        assert entry.source == "ecb" and entry.country == "EA" and entry.change == s.change
        assert SERIES_CONCEPTS[("EA", s.id)] == s.concept
        assert SERIES_UNITS[s.id] == ("amount_currency", "EUR")
        assert s.id in QUFIN_CYCLE and s.id in SERIES
        assert SERIES[s.id].units == "Millions of Euro"


def test_balances_and_the_net_position_are_changed_in_points_levels_in_percent():
    for s in ECB_BOP:
        balance = s.concept.endswith("balance") or s.concept.startswith("net_")
        assert s.change == ("diff" if balance else "pct"), s.id


def test_monthly_data_is_dated_the_20th_two_months_on_and_the_position_three_months_on():
    assert bop_release(date(2026, 9, 1)) == date(2026, 11, 20)
    assert bop_release(date(2026, 10, 1)) == date(2026, 12, 21)  # 20 Dec is a Sunday
    assert bop_stock_release(date(2026, 7, 1)) == date(2026, 12, 22)  # Q3 2026
    assert bop_stock_release(date(2026, 10, 1)) == date(2027, 3, 22)  # Q4 2026
