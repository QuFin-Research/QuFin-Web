"""Bank of Canada Valet connector and series declarations (no network)."""

from datetime import date

import pytest

from app.connectors.boc import BocError, parse_observations
from app.data.boc_ids import BOC_BY_ID, BOC_SERIES
from app.data.indicator_concepts import SERIES_CONCEPTS
from app.jobs.ingest_boc import release_date


def test_observations_are_dated_floats_oldest_first_and_blank_days_skipped():
    body = {
        "observations": [
            {"d": "2026-12-16", "S": {"v": "2.5"}},
            {"d": "2026-12-15", "S": {"v": "2.4"}},
            {"d": "2026-12-14", "S": {"v": ""}},
        ]
    }
    assert parse_observations(body, "S") == [(date(2026, 12, 15), 2.4), (date(2026, 12, 16), 2.5)]


def test_a_missing_or_empty_answer_is_an_error():
    with pytest.raises(BocError):
        parse_observations({}, "S")
    with pytest.raises(BocError, match="no values"):
        parse_observations({"observations": [{"d": "2026-12-14", "S": {"v": ""}}]}, "S")


def test_the_series_sit_under_global_concepts():
    concepts = {SERIES_CONCEPTS[("CA", s.id)] for s in BOC_SERIES}
    assert concepts == {"yield_2y", "yield_10y", "yield_3m", "financial_stress"}


def test_yields_are_dated_the_next_day_and_the_monthly_index_late():
    assert release_date(BOC_BY_ID["BOC_YIELD_2Y"], date(2026, 12, 18)) == date(2026, 12, 21)
    stress = BOC_BY_ID["BOC_FINANCIAL_STRESS"]
    assert release_date(stress, date(2026, 11, 1)) == date(2027, 1, 11)  # the 10th is a Sunday
    assert release_date(stress, date(2026, 12, 1)) == date(2027, 2, 10)
