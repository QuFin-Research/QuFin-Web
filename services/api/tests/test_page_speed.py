"""The pages read many series at once and keep the coverage matrix until the data changes."""

# Fixtures and helpers imported from other test modules are used by name.
# ruff: noqa: F811

from datetime import date, timedelta

from app.jobs import admin_status
from app.stores.macro import MacroSeriesRow, MacroStore
from tests.test_macro_api import db_session, ingested  # noqa: F401  (fixtures)

TODAY = date(2026, 10, 25)


def test_all_series_at_once_gives_what_each_gives_alone(db_session, ingested):
    store = MacroStore(db_session)
    start = TODAY - timedelta(days=500)
    alone = [(v.period, v.value) for v in store.as_of("UNRATE", start=start)]
    assert alone and store.latest_values(start)["UNRATE"] == alone


def test_the_coverage_matrix_is_kept_until_the_data_changes(db_session, ingested):
    first = admin_status.cells_of(db_session, TODAY)
    assert admin_status.cells_of(db_session, TODAY) is first
    assert admin_status.cells_of(db_session, TODAY + timedelta(days=1)) is not first
    second = admin_status.cells_of(db_session, TODAY)
    db_session.get(MacroSeriesRow, "UNRATE").lifecycle = "retired"
    db_session.commit()
    assert admin_status.cells_of(db_session, TODAY) is not second
