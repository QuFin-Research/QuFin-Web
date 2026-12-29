from app.data.candidates import CANDIDATE_BY_ID, LABOUR_COST_CANDIDATES
from app.data.eurostat_calendar import RELEASES
from app.data.gap_ids import EUROSTAT_SERIES


def test_labour_cost_candidates_are_unique_quarterly_eurostat_series_with_a_release_rule():
    assert LABOUR_COST_CANDIDATES == ()  # all served on 29 Dec 2026, on the B-N definition
    for c in LABOUR_COST_CANDIDATES:
        assert CANDIDATE_BY_ID[c.id] is c
        assert c.source == "eurostat" and c.frequency == "Quarterly" and c.months == 3
        assert c.flow in RELEASES and "lcstruct=D1_D4_MD5" in c.key and "nace_r2=B-S" in c.key


def test_the_served_labour_costs_share_one_definition():
    served = [e for e in EUROSTAT_SERIES if e.id.startswith("ESTAT_LCI_")]
    assert len({e.country for e in served}) == len(served) >= 27
    for e in served:
        assert (e.filters["nace_r2"], e.filters["lcstruct"]) == ("B-N", "D1_D4_MD5")
