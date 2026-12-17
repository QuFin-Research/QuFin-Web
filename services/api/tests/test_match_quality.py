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
    assert all(c.match_quality == "" for c in cells if c.status in ("GAP", "NOT_APPLICABLE"))
    declared = [c for c in cells if c.series_id == "STATCAN_ULC"]
    assert declared and declared[0].match_quality == "CLOSE_PROXY" and declared[0].match_note
