"""Bank of Canada Valet connector and series declarations (no network)."""

from datetime import date

import pytest

from app.connectors.boc import BocError, parse_observations
from app.data.boc_ids import BOC_SERIES
from app.data.indicator_concepts import SERIES_CONCEPTS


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


def test_the_three_yields_sit_under_the_global_yield_concepts():
    concepts = {SERIES_CONCEPTS[("CA", s.id)] for s in BOC_SERIES}
    assert concepts == {"yield_2y", "yield_10y", "yield_3m"}
