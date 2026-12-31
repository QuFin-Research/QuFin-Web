"""Older published figures move from a staged copy to its live series (rule 6)."""

from dataclasses import replace
from datetime import date

import pytest

from app.jobs.carry_vintages import CarryError, carry
from app.stores.macro import (
    OPEN_END,
    MacroObservationRow,
    MacroSeriesRow,
    MacroStore,
    SeriesMeta,
)
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

COPY, LIVE = "COPY_X", "LIVE_X"
Q1, Q2, Q0 = date(2026, 1, 1), date(2026, 4, 1), date(2008, 1, 1)
FIRST, SEEN = date(2026, 6, 30), date(2026, 12, 22)
META = SeriesMeta(
    id=COPY, source="eurostat", title="x", units="Index, 2020=100", frequency="Quarterly",
    seasonal_adjustment="Seasonally Adjusted", country="MT", dimension="labour", last_updated=None,
)  # fmt: skip


@pytest.fixture
def store(db_session):  # noqa: F811
    s = MacroStore(db_session)
    s.record_latest(
        META, [(Q0, 90.0), (Q1, 125.6), (Q2, 130.0)], lambda _: FIRST, date(2026, 12, 12), "staged"
    )
    s.record_latest(META, [(Q0, 91.0), (Q1, 138.2), (Q2, 130.0)], lambda _: FIRST, SEEN, "staged")
    db_session.add(_live_row(db_session))
    db_session.flush()
    for period, value in ((Q1, 138.2), (Q2, 130.0)):
        db_session.add(
            MacroObservationRow(
                series_id=LIVE, period=period, realtime_start=FIRST, realtime_end=OPEN_END,
                value=value,
            )
        )  # fmt: skip
    db_session.commit()
    return s


def _live_row(session):
    row = session.get(MacroSeriesRow, COPY)
    return MacroSeriesRow(
        **{c.name: getattr(row, c.name) for c in MacroSeriesRow.__table__.columns}
        | {"id": LIVE, "lifecycle": "live", "vintage_rows": 2}
    )


def _known(store, on=None):
    return {p.period: p.value for p in store.as_of(LIVE, on)}


def test_an_as_of_read_before_the_revision_returns_what_was_published_then(store, db_session):  # noqa: F811
    assert _known(store, date(2026, 12, 1))[Q1] == 138.2  # the fault: not published until later
    before = _known(store)
    [done] = carry(db_session, [(COPY, LIVE)], apply=True)
    assert (done.carried, done.not_served) == (1, (Q0,))
    assert _known(store) == before  # current figures stay
    assert _known(store, date(2026, 12, 21))[Q1] == 125.6
    assert _known(store, SEEN)[Q1] == 138.2
    assert Q0 not in _known(store)  # a period the live series does not serve is not added
    # Run again: nothing more to do.
    [again] = carry(db_session, [(COPY, LIVE)], apply=True)
    assert (again.carried, again.already_there) == (0, 1)


def test_without_apply_nothing_is_written(store, db_session):  # noqa: F811
    [done] = carry(db_session, [(COPY, LIVE)])
    assert done.carried == 1 and _known(store, date(2026, 12, 1))[Q1] == 138.2


def test_a_pair_that_differs_stops_every_pair(store, db_session):  # noqa: F811
    row = db_session.get(MacroObservationRow, (LIVE, Q1, FIRST))
    row.value = 140.0
    db_session.commit()
    with pytest.raises(CarryError, match="current figure is not the copy's"):
        carry(db_session, [(COPY, LIVE)], apply=True)
    assert _known(store, date(2026, 12, 1))[Q1] == 140.0


def test_only_a_staged_copy_of_the_same_measure_is_taken(store, db_session):  # noqa: F811
    with pytest.raises(CarryError, match="not a staged series"):
        carry(db_session, [(LIVE, LIVE)])
    store.record_latest(
        replace(META, id="OTHER", units="Percent"), [(Q1, 1.0)], lambda _: FIRST, SEEN, "staged"
    )
    with pytest.raises(CarryError, match="differ in units"):
        carry(db_session, [("OTHER", LIVE)])
