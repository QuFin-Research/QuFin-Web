"""Eurostat balance of payments and investment position: the same concepts as the BEA series."""

from app.data.bea_ids import BEA_SERIES
from app.data.eurostat_calendar import RELEASES
from app.data.gap_ids import BOP_GEO, EUROSTAT_SERIES
from app.data.indicator_concepts import CONCEPTS
from app.data.macro_catalog import BY_ID

BOP = [s for s in EUROSTAT_SERIES if s.id.startswith("ESTAT_BOP_")]


def test_each_us_balance_of_payments_concept_has_a_eurostat_series_for_every_economy():
    us = {s.concept for s in BEA_SERIES} - {"merchandise_trade_balance"}  # goods: monthly series
    assert {s.concept for s in BOP} == us
    for concept in us:
        countries = {s.country for s in BOP if s.concept == concept}
        assert len(countries) >= 34  # 35 economies, 34 for the capital account (Malta has none)


def test_the_economies_are_the_licensed_ones_without_a_late_quarter():
    countries = set(BOP_GEO)
    assert not {"BA", "MD", "TR", "UA"} & countries  # not licensed, or a quarter behind
    assert {"DE", "FR", "GR", "CH", "NO", "XK"} <= countries
    assert BOP_GEO["GR"] == "EL"  # Greece is "EL" at Eurostat
    capital = {s.country for s in BOP if s.concept == "capital_account_balance"}
    assert "MT" not in capital and "DE" in capital


def test_every_selection_is_one_series_in_euro_and_is_dated_by_the_quarterly_rule():
    ids = [s.id for s in BOP]
    assert len(ids) == len(set(ids)) == 384
    for s in BOP:
        assert s.frequency == "Quarterly" and s.currency == "EUR"
        assert s.filters["partner"] == "WRL_REST" and s.filters["currency"] == "MIO_EUR"
        assert s.filters["sector10"] == "S1" and s.filters["sectpart"] == "S1"
        assert s.concept in CONCEPTS and s.release == "Eurostat Balance of payments"
        assert s.dataset in RELEASES
        assert BY_ID[s.id].source == "eurostat"


def test_positions_are_levels_and_flows_are_credits_and_debits():
    by = {(s.concept, s.country): s for s in BOP}
    assert by[("goods_exports", "DE")].filters["stk_flow"] == "CRE"
    assert by[("goods_imports", "DE")].filters["stk_flow"] == "DEB"
    assert by[("net_international_investment_position", "DE")].filters["stk_flow"] == "N_LE"
    assert by[("external_assets", "DE")].filters["bop_item"] == "FA"
