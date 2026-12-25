"""Release dates by the publisher's own statement, and records of publishers that are late."""

from datetime import date
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.data.macro_catalog import BY_ID
from app.data.publisher_schedules import (
    LATE_AT_SOURCE,
    PAUSES,
    WEEKLY,
    late_note,
    published_due,
)
from app.domain.freshness import assess
from app.jobs import ingest_oecd
from app.stores.macro import MacroObservationRow
from tests.test_macro_api import db_session  # noqa: F401  (fixture)


def fresh(series_id, last, today, frequency="Daily", lags=(1,)):
    return assess(
        title="",
        frequency=frequency,
        last_period=last,
        release_lags=lags,
        today=today,
        published_due=published_due(series_id, last),
        late_note=late_note(series_id, last),
    )


@pytest.mark.parametrize(
    ("last", "due"),
    [
        (date(2026, 12, 9), date(2026, 12, 18)),  # released Friday 11 Dec
        (date(2026, 12, 16), date(2026, 12, 29)),  # 25 and 28 Dec are holidays
        (date(2026, 12, 23), date(2027, 1, 4)),  # so is 1 Jan
    ],
)
def test_the_australian_yields_are_due_on_fridays(last, due):
    assert published_due("RBA_YIELD_10Y", last) == due


def test_a_weekly_table_is_not_late_before_its_day_and_is_after_it():
    last = date(2026, 12, 16)
    assert fresh("RBA_YIELD_2Y", last, date(2026, 12, 28)).usable
    assert not fresh("RBA_YIELD_2Y", last, date(2027, 1, 8)).usable


def test_an_announced_pause_ends():
    last = date(2026, 12, 17)
    assert fresh("BOE_GLC_NOM_2Y", last, date(2027, 1, 4)).usable
    assert not fresh("BOE_GLC_NOM_2Y", last, date(2027, 1, 12)).usable
    # Data that stopped before the pause was late already, and later data has its usual rule.
    assert published_due("BOE_GLC_NOM_2Y", date(2026, 12, 10)) is None
    assert published_due("BOE_GLC_NOM_2Y", date(2027, 1, 4)) is None


def test_a_late_note_explains_but_never_excuses():
    today, last = date(2026, 12, 25), date(2026, 9, 1)
    status = fresh("BIS_CBPOL_IN", last, today, "Monthly", (60,))
    assert status.status == "overdue" and not status.usable
    assert "the publisher is late: the BIS has no value after September" in status.reason
    assert late_note("BIS_CBPOL_IN", date(2026, 10, 1)) == ""  # a newer value ends the note


def test_every_record_names_a_served_series_and_no_other_rule():
    named = [*WEEKLY, *PAUSES, *LATE_AT_SOURCE]
    assert len(named) == len(set(named)) and set(named) <= set(BY_ID)


def test_a_year_filed_as_a_quarter_is_never_stored(db_session):  # noqa: F811
    quarters = [
        (date(1991, 10, 1), 13593.0),
        (date(1992, 1, 1), 3550.0),
        (date(1992, 4, 1), 3303.0),
    ]

    class Client:
        def series(self, *_args):
            return SimpleNamespace(observations=quarters)

    sid = "OECD_BOP_GCRE_TUR"
    ingest_oecd.ingest(Client(), db_session, [sid], today=date(2026, 12, 25), sleep=lambda _s: None)
    stored = dict(
        db_session.execute(
            select(MacroObservationRow.period, MacroObservationRow.value).where(
                MacroObservationRow.series_id == sid
            )
        ).all()
    )
    assert stored[date(1991, 10, 1)] == 4118.0  # the quarter, from the OECD's archive
    assert min(stored) == date(1990, 1, 1) and stored[date(1992, 1, 1)] == 3550.0
