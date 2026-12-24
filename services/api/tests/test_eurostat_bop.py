"""Eurostat balance of payments and investment position: the same concepts as the BEA series."""

from app.data.bea_ids import BEA_SERIES
from app.data.eurostat_calendar import RELEASES
from app.data.gap_ids import BOP_GEO, EUROSTAT_SERIES
from app.data.indicator_concepts import CONCEPTS
from app.data.macro_catalog import BY_ID

BOP = [s for s in EUROSTAT_SERIES if s.id.startswith(("ESTAT_BOP_", "ESTAT_BOPM_"))]


def test_each_us_balance_of_payments_concept_has_one_eurostat_series_for_every_economy():
    # Goods have a monthly series; the current account has its own Eurostat list.
    us = {s.concept for s in BEA_SERIES} - {"merchandise_trade_balance", "current_account"}
    assert {s.concept for s in BOP} == us
    for concept in us:
        countries = [s.country for s in BOP if s.concept == concept]
        assert len(countries) == len(set(countries)) == 35  # one series per economy, never two


def test_the_economies_are_the_licensed_ones_without_a_late_quarter():
    countries = set(BOP_GEO)
    assert not {"BA", "MD", "TR", "UA"} & countries  # not licensed, or a quarter behind
    assert {"DE", "FR", "GR", "CH", "NO", "XK"} <= countries
    assert BOP_GEO["GR"] == "EL"  # Greece is "EL" at Eurostat


def test_the_monthly_table_is_used_wherever_it_is_fresher_and_the_quarterly_elsewhere():
    monthly = [s for s in BOP if s.frequency == "Monthly"]
    assert all(s.dataset == "bop_c6_m" and s.filters["freq"] == "M" for s in monthly)
    assert all(s.id.startswith("ESTAT_BOPM_") for s in monthly)
    by = {(s.concept, s.country): s for s in BOP}
    assert by[("services_balance", "DE")].frequency == "Monthly"
    assert by[("services_balance", "ES")].frequency == "Quarterly"  # Spain: income and capital only
    assert by[("primary_income_balance", "ES")].frequency == "Monthly"
    for iso2 in ("HR", "ME", "MK", "IE", "NL", "CH", "NO", "IS", "CY", "XK"):  # no fresher month
        assert by[("services_balance", iso2)].dataset == "bop_c6_q"
    # The investment position has no monthly table.
    assert all(
        s.frequency == "Quarterly"
        for s in BOP
        if "investment" in s.concept or "external_" in s.concept
    )
    assert by[("capital_account_balance", "MT")].frequency == "Monthly"  # none quarterly after 2023


def test_every_selection_is_one_series_in_euro_and_is_dated_by_a_release_rule():
    ids = [s.id for s in BOP]
    assert len(ids) == len(set(ids)) == 385
    for s in BOP:
        assert s.currency == "EUR" and s.filters["partner"] == "WRL_REST"
        assert s.filters["currency"] == "MIO_EUR"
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
