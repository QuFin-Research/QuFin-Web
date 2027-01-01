"""A series' release and producers change rarely, so FRED is asked for them once a week and not on
every load (rule 28)."""

from datetime import UTC, datetime, timedelta

from app.data.macro_catalog import BY_ID
from app.jobs import ingest_fred
from app.stores.macro import MacroSeriesRow
from tests.test_macro_api import db_session  # noqa: F401

# ruff: noqa: F811


class Client:
    def __init__(self):
        self.asked = 0

    def series(self, series_id):
        from app.connectors.fred import FredSeries

        return FredSeries(series_id, "Unemployment", "Percent", "Monthly", "SA", None)

    def release(self, _series_id):
        from app.connectors.fred import FredRelease

        self.asked += 1
        return FredRelease(50, "Employment Situation", ("U.S. Bureau of Labor Statistics",))


def load(session):
    entry = BY_ID["UNRATE"]
    return ingest_fred.release_details(client, session, entry)


client = Client()


def stored(session, checked):
    session.add(
        MacroSeriesRow(
            id="UNRATE",
            source="fred",
            title="t",
            units="Percent",
            frequency="Monthly",
            seasonal_adjustment="SA",
            country="US",
            dimension="LABOR",
            source_name="BLS",
            release_name="Employment Situation",
            release_checked=checked,
            ingested_at=datetime.now(UTC),
        )
    )
    session.flush()


def test_a_series_asked_this_week_is_not_asked_again(db_session):
    today = datetime.now(UTC).date()
    stored(db_session, today - timedelta(days=6))
    client.asked = 0
    assert load(db_session) == ("BLS", "Employment Situation", today - timedelta(days=6))
    assert client.asked == 0


def test_after_a_week_it_is_asked_again(db_session):
    today = datetime.now(UTC).date()
    stored(db_session, today - timedelta(days=7))
    client.asked = 0
    assert load(db_session) == ("U.S. Bureau of Labor Statistics", "Employment Situation", today)
    assert client.asked == 1


def test_a_new_series_is_asked(db_session):
    client.asked = 0
    assert load(db_session)[2] == datetime.now(UTC).date()
    assert client.asked == 1
