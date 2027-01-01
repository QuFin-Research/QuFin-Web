"""A jump is a change far beyond anything the series has done before (rule 40.4)."""

import csv
from datetime import date

from app.domain.intake import KNOWN_HOLES, KNOWN_JUMPS, load_known_holes
from app.domain.jumps import MIN_CHANGES, jumps


def series(values: list[float]) -> list[tuple[date, float]]:
    return [(date(2020 + i // 12, i % 12 + 1, 1), v) for i, v in enumerate(values)]


CALM = [100.0 + (i % 3) for i in range(48)]


def test_a_change_far_beyond_any_before_is_a_jump():
    found = series([*CALM, 160.0])
    assert jumps(found) == [found[-1][0]]


def test_an_ordinary_change_is_not():
    assert jumps(series([*CALM, 101.0])) == []


def test_a_move_the_series_has_made_twice_before_is_not():
    twice = [*CALM[:10], 170.0, *CALM[11:30], 170.0, *CALM[31:], 160.0]
    assert jumps(series(twice)) == []


def test_a_short_history_is_not_judged():
    assert jumps(series([*CALM[:MIN_CHANGES], 900.0])) == []


def test_a_series_that_crosses_zero_is_judged_in_its_own_units():
    found = series([*[(i * 7 % 11) / 5 - 1 for i in range(48)], 60.0])
    assert jumps(found) == [found[-1][0]]


def test_a_listed_finding_is_raised_again_after_its_review_date(tmp_path):
    path = tmp_path / "known.csv"
    path.write_text(
        "series_id,period,reason,review_after\n"
        "A,2020-01-01,holiday,2026-06-30\n"
        "B,2020-01-01,holiday,2026-07-01\n"
        "C,2020-01-01,,\n",
        encoding="utf-8",
    )
    assert sorted(load_known_holes(date(2026, 7, 1), path)) == ["B", "C"]


def test_a_second_break_of_the_same_size_is_raised_too():
    """One earlier outlier does not hide every later one that is no larger."""
    steps = [*CALM, *[v + 60 for v in CALM], CALM[-1] + 120]
    found = series(steps)
    assert jumps(found) == [found[-1][0]]


def test_every_listed_finding_has_a_review_date():
    for path in (KNOWN_HOLES, KNOWN_JUMPS):
        with path.open(encoding="utf-8", newline="") as file:
            assert all(row["review_after"] for row in csv.DictReader(file)), path.name


def test_one_wrong_figure_that_came_back_does_not_hide_a_later_break():
    """A single bad figure makes two large changes, there and back: they are one event."""
    once = [*CALM[:10], 900.0, *CALM[11:], 160.0]
    found = series(once)
    assert jumps(found) == [found[-1][0]]
