"""Rule 46: a known issue of a series is always shown with it."""

# Fixtures imported from test_macro_api are used by name, which ruff reads as redefinition.

import pytest

from app.data.contract_records import BREAKS
from app.data.macro_catalog import BY_ID
from app.data.match_quality import HISTORY_NOTES, match_of
from app.domain.disclaimers import (
    CALCULATED,
    MERGED,
    disclaimer_section,
    disclaimers_for,
)
from app.domain.intake import load_records
from app.schemas.disclaimer import series_disclaimers


def kinds(series_id):
    return {d.kind for d in disclaimers_for(series_id)}


def test_every_recorded_issue_of_a_live_series_has_its_disclaimer():
    records = load_records()
    for sid in BY_ID:
        found = kinds(sid)
        if sid in records and records[sid].missing_periods not in ("", "0"):
            assert "missing" in found, sid
        if sid in CALCULATED:
            assert "calculated" in found, sid
        if sid in MERGED:
            assert "merged" in found, sid
        if sid in HISTORY_NOTES:
            assert "history" in found, sid
        if match_of(sid).quality != "DIRECT":
            assert "match" in found, sid
    for b in BREAKS:
        assert kinds(b.series_id) & {"break", "merged"}, b.series_id


@pytest.mark.parametrize(
    ("series_id", "kind", "says"),
    [
        ("ESTAT_LCI_MT", "missing", "confidential"),
        ("WTO_EXPORT_VOLUME_KOR", "history", "Korean"),
        ("WTO_EXPORT_VOLUME_CHL", "history", "2012 Q4"),
        ("OECD_TRADE_BALANCE_ARG", "merged", "IMF"),
        ("INEGI_PPI_MANUFACTURING", "merged", "January 1994"),
        ("INEGI_WHOLESALE_REVENUE", "match", "Inflation is taken out"),
        ("SCB_HOUSING_STARTS", "calculated", "Calculated by QuFin"),
    ],
)
def test_the_disclaimer_says_what_the_issue_is(series_id, kind, says):
    assert any(d.kind == kind and says in d.text for d in disclaimers_for(series_id))


def test_no_disclaimer_shows_the_registers_own_shorthand():
    for sid in BY_ID:
        for d in disclaimers_for(sid):
            assert d.text and "OPEN:" not in d.text, (sid, d.text)


def test_a_series_without_an_issue_has_none_and_the_api_gives_the_same_list():
    assert disclaimers_for("PAYEMS") == ()
    given = [(d.kind, d.text) for d in series_disclaimers("ESTAT_LCI_MT")]
    assert given == [(d.kind, d.text) for d in disclaimers_for("ESTAT_LCI_MT")] != []


def test_a_pack_lists_the_disclaimers_of_the_series_it_names():
    text = disclaimer_section("| `ESTAT_LCI_MT` | 141.5 |\n| `PAYEMS` | 1 |")
    assert "## Disclaimers" in text and "confidential" in text and "PAYEMS" not in text
    assert disclaimer_section("no series here") == ""
