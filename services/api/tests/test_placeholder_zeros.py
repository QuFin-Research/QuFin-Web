"""A publisher's 0 that means "no figure" is never stored (rules 12 and 40)."""

from datetime import date, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.data.match_quality import HISTORY_NOTES
from app.data.placeholder_zeros import PLACEHOLDER_ZEROS, ZEROS_KEPT, without_placeholders
from app.data.snb_archive import OLDER_MONTHS, older_months
from app.stores.db import create_all, make_engine
from app.stores.macro import MacroStore, SeriesMeta

VEN = "WB_TRD_VEN"


def test_only_zeros_inside_the_checked_range_are_dropped() -> None:
    values = [
        (date(1990, 1, 1), 9.0),
        (date(1991, 1, 1), 0.0),
        (date(2011, 1, 1), 0.0),
        (date(2000, 1, 1), 3.0),  # a real figure, should the publisher add one
        (date(2012, 1, 1), 0.0),
    ]
    assert without_placeholders(VEN, values) == [values[0], values[3], values[4]]
    assert without_placeholders("ANOTHER", values) == values


def test_every_dropped_range_is_explained_beside_the_series() -> None:
    assert not PLACEHOLDER_ZEROS.keys() & ZEROS_KEPT.keys()
    for series_id, (first, last, reason) in PLACEHOLDER_ZEROS.items():
        assert first < last and len(reason) > 60
        assert "as 0" in HISTORY_NOTES[series_id] or "shows 0" in HISTORY_NOTES[series_id]


def test_zeros_stored_earlier_are_removed_by_the_next_load() -> None:
    engine = make_engine("sqlite://")
    create_all(engine)
    meta = SeriesMeta(
        id=VEN, source="worldbank", title="t", units="US dollars", frequency="Annual",
        seasonal_adjustment="Not Seasonally Adjusted", country="VE", dimension="external",
        last_updated=None, cycle="lagging",
    )  # fmt: skip
    years = [(date(y, 1, 1), 0.0 if 1991 <= y <= 2011 else 5.0 + y) for y in range(1990, 2026)]

    def release(period: date) -> date:
        return period + timedelta(days=500)

    with Session(engine, expire_on_commit=False) as session:
        store = MacroStore(session)
        store.record_latest(meta, years[-14:], release, date(2026, 12, 1))
        session.execute(
            text(
                "INSERT INTO macro_observations (series_id, period, realtime_start, realtime_end, "
                "value) VALUES (:s, '2000-01-01', '2001-06-01', '9999-12-31', 0)"
            ),
            {"s": VEN},
        )
        session.commit()
        store.record_latest(meta, years, release, date(2026, 12, 25))
        held = {v.period.year: v.value for v in store.as_of(VEN)}
    assert 1990 in held and 2012 in held
    assert not any(1991 <= year <= 2011 for year in held)


@pytest.mark.parametrize("series_id", sorted(OLDER_MONTHS))
def test_swiss_archive_months_are_complete_and_only_fill_what_is_missing(series_id: str) -> None:
    months = OLDER_MONTHS[series_id]
    assert [p for p, _ in months] == [date(y, m, 1) for y in (1990, 1991) for m in range(1, 13)]
    assert older_months(series_id, date(1990, 1, 1), date(1992, 1, 1)) == months
    assert older_months(series_id, date(1990, 1, 1), date(1990, 3, 1)) == months[:2]
    assert older_months(series_id, date(2020, 1, 1), date(2020, 1, 1)) == []
