"""Measuring the observations table for the query planner holds the database for seconds, so the
steps of a refresh, which load many at once, leave it to the daily check."""

from sqlalchemy import event

from app.jobs import refresh
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401

# ruff: noqa: F811


def statements(session):
    seen: list[str] = []
    event.listen(session.get_bind(), "before_cursor_execute", lambda *a: seen.append(a[2]))
    MacroStore(session).analyze()
    return [s for s in seen if s.startswith("ANALYZE")]


def test_a_load_by_hand_measures_the_table(db_session, monkeypatch):
    monkeypatch.delenv(refresh.DEFER_ENV, raising=False)
    assert len(statements(db_session)) == 1


def test_a_step_of_a_refresh_does_not(db_session, monkeypatch):
    monkeypatch.setenv(refresh.DEFER_ENV, "1")
    assert statements(db_session) == []
