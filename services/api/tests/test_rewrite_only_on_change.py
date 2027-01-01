"""A load that brings nothing new must not rewrite the history.

FRED answers with a series' whole history each time. Writing it back unchanged held the database
long enough that the other suppliers' loads, running beside it, gave up with "database is locked".
"""

import logging
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from sqlalchemy import event, text

from app.connectors.fred import FredClient
from app.jobs.ingest_fred import ingest
from app.stores import db
from app.stores.macro import MacroSeriesRow, MacroStore, SeriesMeta, Vintage
from tests.test_macro_api import db_session, fred_handler  # noqa: F401  (fixture)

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


def test_only_the_rows_that_differ_are_written(db_session):  # noqa: F811
    store = MacroStore(db_session)
    store.replace_series(META, HISTORY, date(2026, 12, 5))
    statements = written_to(db_session)
    revised = [
        HISTORY[0],
        Vintage(date(2026, 11, 1), date(2026, 12, 4), date(2027, 1, 7), 4.5),
        Vintage(date(2026, 11, 1), date(2027, 1, 8), OPEN, 4.6),
    ]
    assert store.replace_series(META, revised, date(2027, 1, 8)) == 3
    assert sorted(statements) == ["INSERT", "UPDATE"]
    assert [o.value for o in store.as_of("UNRATE")] == [4.4, 4.6]
    assert [o.value for o in store.as_of("UNRATE", date(2026, 12, 20))] == [4.4, 4.5]


def test_a_row_the_source_withdraws_is_deleted(db_session):  # noqa: F811
    store = MacroStore(db_session)
    earlier = Vintage(date(2026, 10, 1), date(2026, 10, 2), date(2026, 11, 5), 4.3)
    store.replace_series(META, [earlier, *HISTORY], date(2026, 12, 5))
    statements = written_to(db_session)
    assert store.replace_series(META, HISTORY, date(2026, 12, 6)) == 2
    assert statements == ["DELETE"]
    assert [o.value for o in store.as_of("UNRATE")] == [4.4, 4.5]
    assert store.as_of("UNRATE", date(2026, 10, 15)) == []


def asked(session, handler=fred_handler, **kwargs) -> list[str]:
    paths: list[str] = []

    def note(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path.rsplit("/", 1)[-1])
        return handler(request)

    client = FredClient("k", transport=httpx.MockTransport(note), sleep=lambda _s: None)
    [result] = ingest(client, session, ["UNRATE"], **kwargs)
    assert result.error is None and result.rows == 3
    return paths


def test_a_series_with_no_new_version_asks_for_no_history(db_session):  # noqa: F811
    assert "observations" in asked(db_session)
    loaded = MacroStore(db_session).ingested_at("UNRATE")
    assert asked(db_session) == ["series"]
    assert MacroStore(db_session).ingested_at("UNRATE") > loaded


def test_a_new_version_asks_for_the_history(db_session):  # noqa: F811
    asked(db_session)

    def newer(request: httpx.Request) -> httpx.Response:
        res = fred_handler(request)
        if request.url.path.endswith("/series"):
            body = res.json()
            body["seriess"][0]["last_updated"] = "2026-11-07 07:48:02-05"
            return httpx.Response(200, json=body)
        return res

    assert "observations" in asked(db_session, newer)


def test_the_history_is_read_again_after_a_week(db_session):  # noqa: F811
    asked(db_session)
    row = db_session.get(MacroSeriesRow, "UNRATE")
    row.release_checked = datetime.now(UTC).date() - timedelta(days=7)
    db_session.commit()
    assert "observations" in asked(db_session)


def test_a_different_start_reads_the_history(db_session):  # noqa: F811
    asked(db_session)
    assert "observations" in asked(db_session, observation_start=date(1980, 1, 1))


def test_a_long_write_is_logged(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(db, "SLOW_WRITE_SECONDS", 0.0)
    engine = db.make_engine(f"sqlite:///{tmp_path / 'slow.db'}")
    with caplog.at_level(logging.WARNING, logger="app.stores.db"), engine.begin() as conn:
        conn.execute(text("CREATE TABLE t (x)"))
        conn.execute(text("INSERT INTO t VALUES (1)"))
    assert "held the database" in caplog.text
    engine.dispose()


def test_a_new_delay_notice_is_read_at_once(db_session):  # noqa: F811
    asked(db_session)
    notice = "At the request of the source, the data is delayed by 1 month."

    def delayed(request: httpx.Request) -> httpx.Response:
        res = fred_handler(request)
        if request.url.path.endswith("/series"):
            body = res.json()
            body["seriess"][0]["notes"] = notice
            return httpx.Response(200, json=body)
        return res

    assert "observations" in asked(db_session, delayed)


def test_two_rows_for_one_period_and_day_are_refused(db_session):  # noqa: F811
    store = MacroStore(db_session)
    store.replace_series(META, HISTORY, date(2026, 12, 5))
    twice = [*HISTORY, Vintage(date(2026, 11, 1), date(2026, 12, 4), OPEN, 9.9)]
    with pytest.raises(ValueError, match="two rows"):
        store.replace_series(META, twice, date(2026, 12, 6))
    db_session.rollback()
    assert [o.value for o in store.as_of("UNRATE")] == [4.4, 4.5]
