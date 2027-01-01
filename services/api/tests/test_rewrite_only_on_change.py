"""A load that brings nothing new must not rewrite the history.

FRED answers with a series' whole history each time. Writing it back unchanged held the database
long enough that the other suppliers' loads, running beside it, gave up with "database is locked".
"""

from datetime import date

from sqlalchemy import event

from app.stores.macro import MacroStore, SeriesMeta, Vintage
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

OPEN = date(9999, 12, 31)
META = SeriesMeta(
    id="UNRATE",
    source="fred",
    title="Unemployment Rate",
    units="Percent",
    frequency="Monthly",
    seasonal_adjustment="Seasonally Adjusted",
    country="US",
    dimension="labor",
    last_updated=None,
    cycle="lagging",
    source_name="U.S. Bureau of Labor Statistics",
    release_name="Employment Situation",
)
HISTORY = [
    Vintage(date(2026, 10, 1), date(2026, 11, 6), OPEN, 4.4),
    Vintage(date(2026, 11, 1), date(2026, 12, 4), OPEN, 4.5),
]


def written_to(session) -> list[str]:
    statements: list[str] = []

    def note(_conn, _cursor, statement, *_args) -> None:
        if statement.startswith(("INSERT", "UPDATE", "DELETE")) and "observation" in statement:
            statements.append(statement.split()[0])

    event.listen(session.get_bind(), "before_cursor_execute", note)
    return statements


def test_the_same_history_again_writes_no_observation(db_session):  # noqa: F811
    store = MacroStore(db_session)
    store.replace_series(META, HISTORY, date(2026, 12, 5))
    loaded = store.ingested_at("UNRATE")
    statements = written_to(db_session)
    assert store.replace_series(META, list(reversed(HISTORY)), date(2026, 12, 6)) == 2
    assert statements == []
    assert store.ingested_at("UNRATE") > loaded  # the load is still recorded


def test_a_changed_history_is_still_replaced(db_session):  # noqa: F811
    store = MacroStore(db_session)
    store.replace_series(META, HISTORY, date(2026, 12, 5))
    statements = written_to(db_session)
    revised = [HISTORY[0], Vintage(date(2026, 11, 1), date(2026, 12, 4), OPEN, 4.6)]
    store.replace_series(META, revised, date(2026, 12, 6))
    assert "DELETE" in statements and "INSERT" in statements
    assert [o.value for o in store.as_of("UNRATE")] == [4.4, 4.6]
