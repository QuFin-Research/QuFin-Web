"""Public finances from Eurostat: each country and measure once, dated late, joined honestly."""

from datetime import date

import httpx

from app.connectors.eurostat import EurostatClient
from app.data.contract_records import BREAKS
from app.data.eurostat_calendar import release_of
from app.data.gap_ids import EUROSTAT_BY_ID, EUROSTAT_SERIES, FISCAL_GEO, NO_DEBT
from app.data.indicator_concepts import CONCEPTS
from app.data.match_quality import HISTORY_NOTES, MATCHES
from app.data.public_finance_archive import OLDER_QUARTERS
from app.data.public_finance_notes import HISTORY
from app.jobs import ingest_eurostat

FISCAL = [s for s in EUROSTAT_SERIES if s.dataset.startswith("gov_10q") and "_DEBTSEC_" not in s.id]


def test_every_country_has_its_measures_and_no_debt_is_claimed_where_the_table_has_none():
    assert len(FISCAL) == 5 * len(FISCAL_GEO) - 2 * len(NO_DEBT) == 151
    assert {s.id for s in FISCAL} == set(HISTORY)
    assert "ESTAT_GOVDEBT_CH" not in EUROSTAT_BY_ID and "ESTAT_GOVDEBTGDP_IS" not in EUROSTAT_BY_ID


def test_amounts_are_unadjusted_and_the_balance_ratio_says_when_it_is_not_adjusted():
    for s in FISCAL:
        ratio = s.unit_kind == "ratio"
        assert (s.currency is None) == ratio == (s.filters["unit"] == "PC_GDP")
        if not ratio:
            assert s.filters.get("s_adj", "NSA") == "NSA"
    raw = {
        s.filters["geo"]
        for s in FISCAL
        if s.concept == "budget_balance_to_gdp" and s.adjustment == "Not Seasonally Adjusted"
    }
    assert raw == {"CH", "NO"}
    assert EUROSTAT_BY_ID["ESTAT_GOVBAL_CH"].currency == "CHF"
    assert EUROSTAT_BY_ID["ESTAT_GOVBAL_BG"].currency == "EUR"


def test_a_quarter_is_dated_after_eurostat_publishes_it():
    for dataset in ("gov_10q_ggnfa", "gov_10q_ggdebt"):
        released = release_of(dataset)(date(2026, 4, 1))
        assert released == date(2026, 10, 30)
        assert (released - date(2026, 6, 30)).days >= 113


def test_the_new_indicator_and_the_notes_reach_the_shared_tables():
    assert CONCEPTS["budget_balance_to_gdp"].name == "Government Budget Balance (% of GDP)"
    assert "withholds" in HISTORY_NOTES["ESTAT_GOVBAL_DK"]
    assert "withholds" not in HISTORY_NOTES["ESTAT_GOVINT_DK"]
    assert MATCHES["ESTAT_GOVBAL_DE"].quality == "CLOSE_PROXY"
    assert "ESTAT_GOVBALGDP_DE" not in MATCHES
    assert {b.effective for b in BREAKS if b.series_id == "ESTAT_GOVINT_IT"} == {date(2010, 1, 1)}


def test_norways_own_quarters_fill_the_years_before_eurostats_table():
    body = {
        "id": ["freq", "time"],
        "size": [1, 2],
        "dimension": {"time": {"category": {"index": {"2000-Q1": 0, "2000-Q2": 1}}}},
        "value": {"0": 319075.0, "1": 326155.0},
    }
    client = EurostatClient(
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, json=body)),
        sleep=lambda _s: None,
    )
    joined = ingest_eurostat.joined_series(
        client, EUROSTAT_BY_ID["ESTAT_GOVDEBT_NO"], None, sleep=lambda _s: None
    )
    periods = [p for p, _ in joined]
    assert periods[0] == date(1995, 10, 1) and len(periods) == 19 == len(set(periods))
    assert periods[-3:] == [date(1999, 10, 1), date(2000, 1, 1), date(2000, 4, 1)]
    assert set(OLDER_QUARTERS) == {"ESTAT_GOVDEBT_NO"}
