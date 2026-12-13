from app.data.candidates import CANDIDATE_BY_ID, LABOUR_COST_CANDIDATES
from app.data.eurostat_calendar import RELEASES


def test_labour_cost_candidates_are_unique_quarterly_eurostat_series_with_a_release_rule():
    assert len(LABOUR_COST_CANDIDATES) == 29
    assert len({c.id for c in LABOUR_COST_CANDIDATES}) == 29
    assert len({c.country for c in LABOUR_COST_CANDIDATES}) == 29
    for c in LABOUR_COST_CANDIDATES:
        assert CANDIDATE_BY_ID[c.id] is c
        assert c.source == "eurostat" and c.frequency == "Quarterly" and c.months == 3
        assert c.flow in RELEASES and "lcstruct=D1_D4_MD5" in c.key and "nace_r2=B-S" in c.key
