# ruff: noqa: F811
"""Match quality of a series against its shared indicator (rule 39)."""

from app.data.macro_catalog import BY_ID
from app.data.match_quality import MATCHES, match_of, usable_across_countries
from app.jobs import coverage_matrix
from tests.test_macro_api import db_session  # noqa: F401  (fixture)


def test_every_decision_names_a_catalogue_series_and_says_why():
    for series_id, match in MATCHES.items():
        assert series_id in BY_ID, series_id
        assert match.quality in ("CLOSE_PROXY", "WEAK_PROXY") and len(match.note) > 10, series_id


def test_a_series_nobody_has_judged_is_direct():
    assert match_of("GDPC1").quality == "DIRECT" and match_of("GDPC1").note == ""
    assert match_of("STATCAN_ULC").quality == "CLOSE_PROXY"


def test_cross_country_use_is_direct_only_unless_the_user_opts_in_and_never_weak():
    assert usable_across_countries(["DIRECT", "DIRECT"])
    assert not usable_across_countries(["DIRECT", "CLOSE_PROXY"])
    assert usable_across_countries(["DIRECT", "CLOSE_PROXY"], allow_close=True)
    assert not usable_across_countries(["DIRECT", "WEAK_PROXY"], allow_close=True)


def test_the_matrix_carries_the_quality_of_a_held_series_and_none_for_a_gap(db_session):
    cells = coverage_matrix.build(db_session)
    assert all(c.match_quality == "" for c in cells if c.status == "NOT_APPLICABLE") and all(
        c.match_quality in ("", "GAP") for c in cells if c.status == "GAP"
    )
    declared = [c for c in cells if c.series_id == "STATCAN_ULC"]
    assert declared and declared[0].match_quality == "CLOSE_PROXY" and declared[0].match_note


def test_a_weak_proxy_sits_under_its_own_country_concept_and_names_what_it_stands_in_for():
    from app.data.indicator_concepts import SERIES_CONCEPTS
    from app.data.match_quality import PROXY_FOR

    assert set(PROXY_FOR) == {s for s, m in MATCHES.items() if m.quality == "WEAK_PROXY"}
    for series_id, (iso2, shared) in PROXY_FOR.items():
        own = SERIES_CONCEPTS[(iso2, series_id)]
        assert own.startswith(("ca_", "au_", "ea_")) and own != shared


def test_canadas_claims_carry_their_unexplained_jump_wherever_they_are_read():
    """The owner's exception of 28 Dec 2026: loaded only with the warning beside it."""
    from app.data.contract_records import BREAKS
    from app.data.indicator_concepts import CONCEPTS
    from app.data.match_quality import HISTORY_NOTES

    series_id = "STATCAN_EI_CLAIMS"
    shown = (
        CONCEPTS["ca_employment_insurance_claims"].explanation,
        match_of(series_id).note,
        HISTORY_NOTES[series_id],
    )
    assert all("January 2007" in text and "explained" in text for text in shown)
    assert any(b.series_id == series_id and b.kind == "unexplained jump" for b in BREAKS)


def test_the_gap_a_weak_proxy_stands_in_for_stays_a_gap_and_says_so(db_session, monkeypatch):
    monkeypatch.setitem(coverage_matrix.NOT_PUBLISHED_FOR, "commercial_property_prices", ())
    cells = coverage_matrix.build(db_session)
    gap = next(
        c for c in cells if c.iso3 == "CAN" and c.concept_key == "commercial_property_prices"
    )
    assert gap.status == "GAP" and gap.match_quality == "GAP"
    assert "STATCAN_COMMERCIAL_CONSTRUCTION_PRICES" in gap.match_note


def test_every_recorded_history_limit_is_a_catalogued_series_with_a_stated_reason():
    """Rule 40: a short or holed series carries a reason, shown beside the indicator."""
    from app.data.macro_catalog import BY_ID
    from app.data.match_quality import HISTORY_NOTES

    for series_id, reason in HISTORY_NOTES.items():
        assert series_id in BY_ID, series_id
        assert len(reason) > 60, series_id
