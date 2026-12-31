"""No staged copy is deleted while it holds something its live series lacks (rules 6 and 34)."""

from datetime import date

import pytest
from sqlalchemy import text

from app import cli
from app.jobs import staged_check
from app.jobs.ingest_staged import prune_staged
from app.jobs.staged_check import CANARY, CanaryError, WouldLoseError, check, prove
from app.stores.macro import OPEN_END, MacroObservationRow, MacroSeriesRow, MacroStore
from tests.staging import plant_canary
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

COPY, LIVE = "CAND_X", "X"
Q1, Q2 = date(2026, 1, 1), date(2026, 4, 1)
FIRST, EVE, SEEN = date(2026, 6, 30), date(2026, 12, 21), date(2026, 12, 22)
SAME = [(Q1, FIRST, OPEN_END, 1.0), (Q2, FIRST, OPEN_END, 2.0)]


@pytest.fixture
def put(db_session):  # noqa: F811
    plant_canary(db_session)

    def _put(series_id, lifecycle, rows):
        db_session.add(
            MacroSeriesRow(
                id=series_id, source="eurostat", title="x", units="Index", frequency="Quarterly",
                seasonal_adjustment="SA", country="MT", dimension="labour", ingested_at=cli_now(),
                lifecycle=lifecycle,
            )
        )  # fmt: skip
        db_session.flush()
        for period, start, end, value in rows:
            db_session.add(
                MacroObservationRow(
                    series_id=series_id, period=period, realtime_start=start, realtime_end=end,
                    value=value,
                )
            )  # fmt: skip
        db_session.commit()

    return _put


def cli_now():
    from datetime import UTC, datetime

    return datetime(2026, 12, 31, tzinfo=UTC)


def test_a_copy_the_live_series_holds_in_full_can_go(put, db_session):  # noqa: F811
    put(COPY, "staged", SAME)
    put(LIVE, "live", SAME)
    [found] = check(db_session, {COPY: None})
    assert found.safe and found.live_id == LIVE
    assert prune_staged(db_session, {COPY: LIVE}) == 1
    assert MacroStore(db_session).lifecycle_of(COPY) is None


@pytest.mark.parametrize(
    ("copy", "live", "said"),
    [
        (SAME, SAME[1:], "1 periods missing"),
        (SAME, [(Q1, FIRST, OPEN_END, 1.5), SAME[1]], "1 current figures different"),
        # Equal today, and still the only record of what was published before the revision.
        ([(Q1, FIRST, EVE, 0.5), (Q1, SEEN, OPEN_END, 1.0)], SAME, "1 older figures missing"),
    ],
)
def test_a_copy_that_holds_more_is_never_deleted(put, db_session, copy, live, said):  # noqa: F811
    put(COPY, "staged", copy)
    put(LIVE, "live", live)
    put("CAND_FINE", "staged", SAME[1:])
    with pytest.raises(WouldLoseError, match=said):
        prune_staged(db_session, {"CAND_FINE": LIVE, COPY: LIVE})
    store = MacroStore(db_session)
    assert store.lifecycle_of(COPY) == store.lifecycle_of("CAND_FINE") == "staged"  # all or none
    assert prune_staged(db_session, {COPY: LIVE}, accepted=[COPY]) == 1  # the owner's decision


def test_a_copy_with_no_live_series_to_compare_is_held(put, db_session):  # noqa: F811
    put(COPY, "staged", SAME)
    with pytest.raises(WouldLoseError, match="no live series is named"):
        prune_staged(db_session, {COPY: None})


def test_the_date_mistake_of_31_dec_2026_is_caught(put, db_session, monkeypatch):  # noqa: F811
    """SQLite reads a DATE column as a number, so `realtime_end < '9999'` never matches a row and
    a hand-written check reported "no older figures" where there were hundreds."""
    count = "SELECT count(*) FROM macro_observations WHERE series_id = :s AND realtime_end "
    say = {"s": CANARY[0]}
    assert db_session.scalar(text(count + "< '9999'"), say) == 0  # the mistake
    assert db_session.scalar(text(count + "<> '9999-12-31'"), say) == 1  # the truth
    prove(db_session)
    put(COPY, "staged", [(Q1, FIRST, EVE, 0.5), (Q1, SEEN, OPEN_END, 1.0)])
    put(LIVE, "live", SAME)
    monkeypatch.setattr(staged_check, "_is_older", lambda row: False)
    with pytest.raises(CanaryError, match="missed the older figure"):
        prune_staged(db_session, {COPY: LIVE})
    assert MacroStore(db_session).lifecycle_of(COPY) == "staged"


def test_a_comparison_that_finds_nothing_is_caught(put, db_session, monkeypatch):  # noqa: F811
    monkeypatch.setattr(staged_check, "compare", lambda copy, live: staged_check.Lacking())
    with pytest.raises(CanaryError):
        prove(db_session)


def test_without_the_known_series_there_is_no_result(db_session):  # noqa: F811
    with pytest.raises(CanaryError, match="cannot be proved"):
        check(db_session, {})


def test_the_command_removes_nothing_it_is_not_named(put, db_session, monkeypatch, capsys):  # noqa: F811
    from contextlib import nullcontext

    put(COPY, "staged", SAME)
    put(LIVE, "live", SAME)
    monkeypatch.setattr(cli, "upgrade_to_head", lambda engine: None)
    monkeypatch.setattr(cli, "get_engine", lambda: None)
    monkeypatch.setattr(cli, "session_scope", lambda: nullcontext(db_session))
    monkeypatch.setattr(cli.doctor, "backup_database", lambda session: "backup.db")
    run = cli.main
    assert run(["prune-staged", "--yes"]) == 1  # no names: only listed
    assert run(["prune-staged", f"{COPY}={LIVE}"]) == 1  # no --yes: only checked
    assert run(["staged-check"]) == 0
    assert MacroStore(db_session).lifecycle_of(COPY) == "staged"
    assert run(["prune-staged", f"{COPY}={LIVE}", "--yes"]) == 0
    assert MacroStore(db_session).lifecycle_of(COPY) is None
    assert "backup.db" in capsys.readouterr().out
