from datetime import date

import pytest

from app.connectors.throttle import RestingError, Throttle, pauses
from app.data.official_dates import rescheduled
from app.data.release_clocks import clock_for

TYPED = (date(2027, 1, 13), date(2027, 2, 11), date(2027, 3, 10))


def test_a_supplier_under_a_notice_is_not_asked_until_its_date(tmp_path):
    now = [1_000.0]
    gate = Throttle(tmp_path / "t.db", clock=lambda: now[0])
    gate.pause("abs-gfs", "site moving", until=2_000.0)
    with pytest.raises(RestingError, match="site moving"):
        gate.book("abs", 0.0, urgent=True)  # the same supplier, however urgent
    now[0] = 2_001.0
    assert gate.paused() == {}
    assert gate.book("abs", 0.0, urgent=True) == 0.0


def test_a_notice_can_be_ended(tmp_path, monkeypatch):
    monkeypatch.setenv("QUFIN_THROTTLE_FILE", str(tmp_path / "t.db"))
    Throttle().pause("abs", "outage", until=4e9)
    assert "outage" in pauses(["abs", "fred"])["abs"]
    assert Throttle().resume("abs")
    assert pauses(["abs"]) == {}


@pytest.mark.parametrize(
    ("calendar", "days", "moved", "unlisted"),
    [
        ([], TYPED, {}, []),  # no calendar read: nothing to say
        ([date(2026, 12, 10)], TYPED, {}, []),  # it does not reach that far yet
        (list(TYPED), TYPED, {}, []),
        (
            [date(2027, 1, 13), date(2027, 2, 13), date(2027, 3, 10)],
            (date(2027, 1, 13), date(2027, 2, 13), date(2027, 3, 10)),
            {date(2027, 2, 13): date(2027, 2, 11)},
            [],
        ),
        ([date(2027, 1, 13), date(2027, 3, 10)], TYPED, {}, [date(2027, 2, 11)]),
    ],
)
def test_the_publishers_calendar_moves_a_typed_day(calendar, days, moved, unlisted):
    assert rescheduled(TYPED, calendar) == (days, moved, unlisted)


@pytest.mark.parametrize(
    ("release", "timed"),
    [
        ("Eurostat Short-term business statistics: retail trade", True),
        ("Eurostat National accounts: employment", True),
        ("Eurostat Industrial producer prices", True),
        ("Eurostat Labour cost index", False),  # not one the protocol note covers
    ],
)
def test_a_eurostat_report_with_a_suffix_keeps_its_hour(release, timed):
    assert (clock_for("eurostat", release) is not None) is timed
