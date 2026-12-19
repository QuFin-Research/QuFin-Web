from datetime import date

from app.jobs.completeness_audit import _holes


def test_holes_counts_the_periods_missing_inside_a_series():
    months = [date(2020, 1, 1), date(2020, 2, 1), date(2020, 5, 1)]
    assert _holes(months, 1) == 2
    assert _holes([date(2020, 1, 1), date(2020, 4, 1), date(2021, 1, 1)], 3) == 2
    assert _holes([date(2020, 1, 1), date(2020, 2, 1)], 1) == 0
