"""Statistics Canada connector and series declarations (no network)."""

from datetime import date

import pytest

from app.connectors.statcan import StatcanError, parse_points
from app.data.indicator_concepts import SERIES_CONCEPTS
from app.data.statcan_ids import EARLIER, STATCAN_SERIES
from app.jobs.ingest_statcan import check_factor, release_date


def _body(*points, status="SUCCESS"):
    return [{"status": status, "object": {"vectorDataPoint": list(points)}}]


def _p(period, value, scalar=3):
    return {"refPer": period, "value": value, "scalarFactorCode": scalar}


def test_points_are_dated_numbers_oldest_first_and_blank_cells_are_skipped():
    body = _body(_p("2026-02-01", 2.5), _p("2026-01-01", 1.5), _p("2026-03-01", None))
    assert parse_points(body, 3) == [(date(2026, 1, 1), 1.5), (date(2026, 2, 1), 2.5)]


def test_a_rescaled_table_is_an_error_not_a_silent_change_of_units():
    with pytest.raises(StatcanError, match="scale"):
        parse_points(_body(_p("2026-01-01", 1.0, scalar=6)), 3)


def test_a_failed_or_empty_answer_is_an_error():
    with pytest.raises(StatcanError):
        parse_points(_body(status="FAILED"), 3)
    with pytest.raises(StatcanError, match="no values"):
        parse_points(_body(_p("2026-01-01", None)), 3)


def test_release_dates_are_clamped_to_the_month_and_rolled_off_weekends():
    ip = next(s for s in STATCAN_SERIES if s.id == "STATCAN_IP")  # two months on, the 30th
    assert release_date(ip, date(1998, 1, 1)) == date(1998, 3, 30)
    assert release_date(ip, date(1997, 12, 1)) == date(
        1998, 3, 2
    )  # no 30th of February: the 28th, a Saturday
    assert release_date(ip, date(2026, 9, 1)) == date(2026, 11, 30)
    employment = next(s for s in STATCAN_SERIES if s.id == "STATCAN_EMPLOYMENT")
    assert release_date(employment, date(2026, 11, 1)) == date(2026, 12, 14)  # a Monday


def test_every_series_has_a_concept_and_one_series_per_concept():
    concepts = [SERIES_CONCEPTS[("CA", s.id)] for s in STATCAN_SERIES]
    assert len(concepts) == len(set(concepts)) == len(STATCAN_SERIES)


def test_the_batches_are_declared_once_per_concept_and_scale():
    ids = {s.id for s in STATCAN_SERIES}
    assert {"STATCAN_CORE_CPI", "STATCAN_RETAIL_VOLUME", "STATCAN_BUILDING_PERMITS"} <= ids
    assert len(ids) == len(STATCAN_SERIES) == 40


def test_the_older_factory_table_must_still_fit_by_its_factor():
    older = EARLIER["STATCAN_IP"][0]
    table = [(date(1997, m, 1), 100.0) for m in range(1, 13)] + [(date(2005, 1, 1), 100.0)]
    now = [(date(1997, m, 1), 100.3) for m in range(1, 13)]
    check_factor(table, [*now, (date(2005, 1, 1), 104.4)], older)  # later years may drift
    with pytest.raises(StatcanError, match="no longer fits"):
        check_factor(table, [(p, v * 1.1) for p, v in now], older)  # a new base year
    with pytest.raises(StatcanError, match="no longer fits"):
        check_factor(table, [(date(2020, 1, 1), 100.0)], older)  # nothing to compare
