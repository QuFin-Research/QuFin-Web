from datetime import date
from types import SimpleNamespace

from app.data.candidates import CANDIDATE_BY_ID, LABOUR_COST_CANDIDATES
from app.data.eurostat_calendar import RELEASES
from app.data.gap_ids import EUROSTAT_BY_ID, EUROSTAT_SERIES, SERVED_FROM
from app.data.match_quality import HISTORY_NOTES
from app.jobs.ingest_eurostat import joined_series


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


def test_the_whole_economy_index_sits_beside_every_business_one_and_says_what_differs():
    whole = [e for e in EUROSTAT_SERIES if e.concept == "labour_cost_whole_economy"]
    business = {e.country for e in EUROSTAT_SERIES if e.id.startswith("ESTAT_LCI_")}
    assert {e.country for e in whole} == business and len(whole) == len(business) == 29
    for e in whole:
        assert (e.filters["nace_r2"], e.filters["lcstruct"]) == ("B-S", "D1_D4_MD5")
        assert "public administration, schools and hospitals" in HISTORY_NOTES[e.id]


def test_periods_left_out_for_an_unexplained_jump_are_not_read():
    given = [(date(2008, 10, 1), 90.0), (date(2009, 1, 1), 95.0)]
    client = SimpleNamespace(series=lambda *_a, **_k: SimpleNamespace(observations=given))
    assert {"ESTAT_LABOUR_COST_EL": date(2009, 1, 1)} == SERVED_FROM
    assert joined_series(client, EUROSTAT_BY_ID["ESTAT_LABOUR_COST_EL"], None) == given[1:]
    assert joined_series(client, EUROSTAT_BY_ID["ESTAT_LABOUR_COST_RO"], None) == given
