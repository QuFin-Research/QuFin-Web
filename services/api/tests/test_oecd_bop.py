"""OECD balance of payments beyond Europe: the same concepts as the BEA and Eurostat series."""

from app.data.bea_ids import BEA_SERIES
from app.data.gap_ids import EUROSTAT_SERIES, OECD_FLOW_SERIES
from app.data.indicator_concepts import CONCEPTS
from app.data.macro_catalog import BY_ID

BOP = [s for s in OECD_FLOW_SERIES if s.id.startswith("OECD_BOP_")]


def test_the_concepts_are_the_us_components_the_goods_balance_aside():
    us = {s.concept for s in BEA_SERIES if s.id.startswith("BEA_ITA_")}
    us -= {"merchandise_trade_balance"}
    assert {s.concept for s in BOP} == us
    assert all(s.concept in CONCEPTS for s in BOP)


def test_the_economies_are_those_eurostat_does_not_cover():
    eurostat = {s.country for s in EUROSTAT_SERIES if s.id.startswith("ESTAT_BOP_")}
    countries = {s.country for s in BOP}
    assert len(countries) == 19 and not countries & eurostat
    assert "US" not in countries
    capital = {s.country for s in BOP if s.concept == "capital_account_balance"}
    assert capital == countries - {"CO", "MX", "TR"}


def test_each_key_is_fully_specified_in_us_dollars_and_cataloged():
    ids = [s.id for s in BOP]
    assert len(ids) == len(set(ids)) == 147
    for s in BOP:
        parts = s.key.split(".")
        assert len(parts) == 8 and parts[1] == "WXD" and parts[6:] == ["USD_EXC", "N"]
        assert s.currency == "USD" and s.release == "OECD Balance of payments"
        assert BY_ID[s.id].source == "oecd"


def test_flows_are_credits_and_debits_and_balances_are_balances():
    by = {(s.concept, s.country): s.key.split(".") for s in BOP}
    assert by[("goods_exports", "CA")][2:4] == ["G", "C"]
    assert by[("goods_imports", "CA")][2:4] == ["G", "D"]
    assert by[("services_balance", "JP")][2:4] == ["S", "B"]
