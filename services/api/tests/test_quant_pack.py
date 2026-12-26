"""The scorecard pack uses only what was known on each date, and its one test is honest about what
it shows (rules 6, 20; S7)."""

from datetime import date, timedelta

import pytest

from app.jobs import quant_pack as qp
from app.jobs.scorecard import bias_backtest, indicator_statuses
from app.stores.macro import OPEN_END, MacroStore, Vintage
from app.stores.replay import ReplayStore
from tests.test_macro_api import db_session, ingested  # noqa: F401  (shared fixtures)


@pytest.fixture
def stores(db_session, ingested):  # noqa: F811
    return MacroStore(db_session), ReplayStore(db_session)


def test_the_replay_store_answers_as_the_database_does(stores):
    plain, replay = stores
    first = plain.as_of("UNRATE")[0].period
    for day in (None, *(date(y, 7, 1) for y in range(first.year, 2027, 3))):
        for start, end in ((None, None), (date(2020, 3, 1), date(2022, 1, 1))):
            assert list(replay.as_of("UNRATE", day, start, end)) == list(
                plain.as_of("UNRATE", day, start, end)
            )
    for since in (first, date(2022, 1, 1), date(2100, 1, 1)):
        assert replay.first_releases(since, "UNRATE") == plain.first_releases(since, "UNRATE")
    assert indicator_statuses(replay, date(2024, 1, 1)) == indicator_statuses(
        plain, date(2024, 1, 1)
    )


def test_a_replay_never_sees_a_later_revision():
    day, revised = date(2020, 1, 1), date(2020, 6, 1)
    rows = [
        Vintage(day, date(2020, 2, 1), revised - timedelta(days=1), 1.0),
        Vintage(day, revised, OPEN_END, 9.0),
    ]
    store = ReplayStore.__new__(ReplayStore)
    store.__dict__["_rows"] = {"X": ([day, day], rows)}
    assert [v.value for v in store.as_of("X", date(2020, 1, 31))] == []
    assert [v.value for v in store.as_of("X", date(2020, 5, 31))] == [1.0]
    assert [v.value for v in store.as_of("X", revised)] == [9.0]


def test_months_already_worked_out_give_the_same_gate(stores, db_session):  # noqa: F811
    start, end = date(2023, 1, 1), date(2023, 6, 1)
    known = {d: indicator_statuses(stores[1], d) for d in qp.month_starts(start, end)}
    assert bias_backtest(db_session, start, end, stores[1], known) == bias_backtest(
        db_session, start, end, stores[0]
    )


# --- the test against the dollar --------------------------------------------------------------

MONTHS = qp.month_starts(date(2015, 1, 1), date(2020, 1, 1))


def prices(moves):
    """One price on the 2nd of each month, moved by `moves` over the month that follows."""
    level, out = 100.0, []
    for day, move in zip(MONTHS, moves, strict=True):
        out.append((day + timedelta(days=1), level))
        level *= 1 + move / 100
    return out


def test_a_score_that_knows_the_move_is_always_right_and_the_reverse_never():
    moves = [1 if n % 3 else -2 for n in range(len(MONTHS))]
    right = qp.against(list(zip(MONTHS, moves, strict=True)), prices(moves), 1)
    wrong = qp.against([(d, -m) for d, m in zip(MONTHS, moves, strict=True)], prices(moves), 1)
    assert right.hits == 100 and wrong.hits == 0
    assert right.correlation == pytest.approx(1) and right.apart == right.months


def test_a_score_formed_a_month_late_gets_no_credit_for_the_past():
    moves = [1 if n % 2 else -1 for n in range(len(MONTHS))]
    late = [(d, moves[n - 1] if n else 1) for n, d in enumerate(MONTHS)]
    assert qp.against(late, prices(moves), 1).hits == 0


def test_overlapping_results_are_not_counted_as_separate():
    found = qp.against([(d, 1.0) for d in MONTHS], prices([1] * len(MONTHS)), 3)
    assert found.apart == found.months // 3
    assert found.hits == found.rises == 100  # no better than always saying "up"
    assert found.correlation is None


def test_little_history_gives_no_result():
    assert qp.against([(d, 1.0) for d in MONTHS[:12]], prices([1] * len(MONTHS)), 1) is None
