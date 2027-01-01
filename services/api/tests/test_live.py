"""A figure reaches the calendar and open pages the moment it is stored, with its delay."""

# Fixtures and helpers imported from the other test modules are used by name.
# ruff: noqa: F811

import json
from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient

from app.routes import live
from app.stores import arrivals
from app.stores.macro import MacroSeriesRow, MacroStore, SeriesMeta
from app.stores.taxonomy import EconomicEventRow
from tests.test_admin_api import TODAY, app, factory_and_app, store_series  # noqa: F401


def load(factory, periods):
    meta = SeriesMeta(
        id="UNRATE",
        source="fred",
        title="Unemployment",
        units="Percent",
        frequency="Monthly",
        seasonal_adjustment="Seasonally Adjusted",
        country="US",
        dimension="labour",
        last_updated=None,
    )
    with factory() as session:
        MacroStore(session).record_latest(meta, periods, lambda p: p + timedelta(days=35), TODAY)


def schedule(factory, due):
    with factory() as session:
        session.query(EconomicEventRow).delete()
        session.add(
            EconomicEventRow(
                series_id="UNRATE",
                period=date(2026, 10, 1),
                release_date=due.date(),
                release_at=due,
                status="scheduled",
            )
        )
        session.commit()


def landed(factory_and_app, monkeypatch):
    factory, app = factory_and_app
    store_series(factory)
    schedule(factory, datetime.now(UTC) - timedelta(seconds=40))
    held = [(date(2026, m, 1), 4.0 + m / 10) for m in range(1, 9)]
    load(factory, [*held, (date(2026, 9, 1), 5.4), (date(2026, 10, 1), 4.2)])
    monkeypatch.setattr(live, "STREAM_SECONDS", 0)
    return factory, TestClient(app)


def figures(text):
    return [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: ")]


def test_the_calendar_shows_a_figure_at_once_with_its_delay(factory_and_app, monkeypatch):
    factory, client = landed(factory_and_app, monkeypatch)
    with factory() as session:
        row = session.query(EconomicEventRow).one()
        assert (row.status, row.actual_value) == ("released", 4.2)  # no rebuild needed
    day = datetime.now(UTC).date()
    window = {"from": str(day - timedelta(days=1)), "to": str(day + timedelta(days=1))}
    [event] = client.get("/v1/macro/calendar", params=window).json()
    assert event["actualValue"] == 4.2 and 40 <= event["delaySeconds"] < 100


def test_the_feed_sends_what_the_page_has_not_seen(factory_and_app, monkeypatch):
    _factory, client = landed(factory_and_app, monkeypatch)
    res = client.get("/v1/macro/calendar/stream", params={"after": 0})
    assert res.headers["content-type"].startswith("text/event-stream")
    sent = figures(res.text)
    assert [f["value"] for f in sent] == [5.4, 4.2]  # a revision and the new month
    assert sent[1]["delaySeconds"] >= 40
    seen = {"Last-Event-ID": str(sent[-1]["id"])}
    assert figures(client.get("/v1/macro/calendar/stream", headers=seen).text) == []
    # A page that just opened is sent only what arrives from then on.
    assert figures(client.get("/v1/macro/calendar/stream").text) == []


def test_a_source_on_trial_is_never_sent(factory_and_app, monkeypatch):
    factory, client = landed(factory_and_app, monkeypatch)
    with factory() as session:
        session.get(MacroSeriesRow, "UNRATE").lifecycle = "staged"
        session.commit()
    assert figures(client.get("/v1/macro/calendar/stream", params={"after": 0}).text) == []


def test_a_figure_seen_before_its_time_has_no_delay():
    now = datetime.now(UTC)
    assert arrivals.delay_seconds(now - timedelta(seconds=5), now) is None
    assert arrivals.delay_seconds(now, None) is None
