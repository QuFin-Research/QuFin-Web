"""The BLS API and FRED are timed on the same series at the same moments, and only the seconds
are kept."""

# Fixtures and helpers imported from the other test modules are used by name.
# ruff: noqa: F811

from datetime import UTC, date, datetime, timedelta

from app.connectors.base import SourceError
from app.jobs import race
from app.stores.jobs import BlockStore
from app.stores.taxonomy import EconomicEventRow
from tests.test_admin_api import app, factory_and_app, store_series  # noqa: F401

DUE = datetime(2027, 1, 8, 13, 30, tzinfo=UTC)
DEC = date(2026, 12, 1)
NOV = date(2026, 11, 1)


class Clock:
    def __init__(self):
        self.now = DUE

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += timedelta(seconds=seconds)


def from_second(clock, seconds):
    def latest(wanted):
        ready = clock.now >= DUE + timedelta(seconds=seconds)
        return {i: DEC if ready else NOV for i in wanted}

    return latest


ENTRY = race.Entry("UNRATE", DEC, DUE)


def test_each_source_is_timed_and_a_landed_release_is_still_raced(factory_and_app):
    factory, _app = factory_and_app
    store_series(factory)
    with factory() as session:
        session.query(EconomicEventRow).delete()
        session.add(
            EconomicEventRow(
                series_id="UNRATE",
                period=DEC,
                release_date=DUE.date(),
                release_at=DUE,
                status="released",
            )
        )
        session.commit()
        assert race.due(session, DUE + timedelta(seconds=1)) == {DUE: [ENTRY]}
        assert race.due(session, DUE - timedelta(seconds=1)) == {}
    clock = Clock()
    sources = {"bls": from_second(clock, 40), "fred": from_second(clock, 300)}
    race.run(factory, [ENTRY], sources, clock=clock, sleep=clock.sleep, say=lambda _t: None)
    with factory() as session:
        [kept] = race.results(session).values()
        assert (kept["bls"], kept["fred"]) == (40, 300)
        assert "40 s" in race.report(session)


def test_a_refusal_blocks_that_source_and_the_other_runs_on(factory_and_app):
    factory, _app = factory_and_app
    clock, asked = Clock(), []

    def refused(_wanted):
        asked.append(1)
        raise SourceError("bls returned 403: forbidden")

    race.run(
        factory,
        [ENTRY],
        {"bls": refused, "fred": from_second(clock, 60)},
        clock=clock,
        sleep=clock.sleep,
        say=lambda _t: None,
    )
    with factory() as session:
        assert len(asked) == 1 and "bls" in BlockStore(session).all()
        assert race.results(session)[ENTRY.key()]["fred"] == 60


def test_a_figure_that_never_comes_ends_with_the_window(factory_and_app):
    factory, _app = factory_and_app
    clock = Clock()
    race.run(
        factory,
        [ENTRY],
        {"fred": from_second(clock, 10**6)},
        clock=clock,
        sleep=clock.sleep,
        say=lambda _t: None,
    )
    assert clock.now - DUE == race.FOR
