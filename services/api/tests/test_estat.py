"""e-Stat (Japan) API: answer parsing, errors, ingest of the core CPI."""

# ruff: noqa: F811

from datetime import date

import httpx
import pytest

from app.connectors.estat import EstatClient, EstatError, parse_values
from app.data.macro_catalog import BY_ID
from app.jobs import ingest_estat
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)


def body(values, status="0"):
    return {
        "GET_STATS_DATA": {
            "RESULT": {"STATUS": status, "ERROR_MSG": "bad appId"},
            "STATISTICAL_DATA": {"DATA_INF": {"VALUE": values}},
        }
    }


VALUES = [
    {"@time": "2026001010", "$": "2.2"},
    {"@time": "2026000000", "$": "2.9"},  # a whole year: skipped
    {"@time": "2026000909", "$": "-"},  # blank cell: skipped
    {"@time": "2026000808", "$": "1.9"},
]


def client(payload):
    return EstatClient(
        "KEY",
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=payload)),
        sleep=lambda _s: None,
    )


def test_months_are_read_and_years_and_blanks_skipped():
    assert parse_values(body(VALUES)) == [(date(2026, 8, 1), 1.9), (date(2026, 10, 1), 2.2)]
    assert parse_values(body(VALUES[0]))[0] == (date(2026, 10, 1), 2.2)  # a single value


def test_a_refusal_in_a_200_answer_is_an_error_without_the_key():
    with pytest.raises(EstatError, match="bad appId"):
        parse_values(body(VALUES, status="100"))
    with pytest.raises(EstatError):
        parse_values({"nothing": 1})
    with pytest.raises(EstatError):
        parse_values(body([]))


def test_ingest_stores_the_core_rate_dated_the_next_month(db_session):
    results = ingest_estat.ingest(
        client(body(VALUES)),
        db_session,
        ["ESTAT_CPI_CORE_JP"],
        date(1990, 1, 1),
        today=date(2026, 12, 1),
    )
    assert results[0].error is None and results[0].rows == 2
    meta = MacroStore(db_session).get_series("ESTAT_CPI_CORE_JP")
    assert meta.country == "JP" and meta.frequency == "Monthly"
    assert BY_ID["ESTAT_CPI_CORE_JP"].source == "estat"
    assert ingest_estat.cpi_release(date(2026, 10, 1)) == date(2026, 11, 24)
    assert ingest_estat.cpi_release(date(2026, 11, 1)) == date(2026, 12, 24)


def test_the_japan_oecd_series_are_monthly_indices_of_the_two_gap_concepts():
    from app.data.gap_ids import OECD_FLOW_BY_ID

    for sid, concept in (
        ("OECD_IP_JPN", "industrial_production"),
        ("OECD_RETAIL_JPN", "retail_trade_volume"),
    ):
        spec = OECD_FLOW_BY_ID[sid]
        assert spec.country == "JP" and spec.frequency == "Monthly" and spec.concept == concept
        assert spec.key.startswith("JPN.M.") and BY_ID[sid].source == "oecd"


def test_china_oecd_series_are_declared_with_full_keys_and_the_right_concepts():
    from app.data.gap_ids import OECD_FLOW_BY_ID
    from app.data.indicator_concepts import SERIES_CONCEPTS

    money, bond = OECD_FLOW_BY_ID["OECD_M3_CHN"], OECD_FLOW_BY_ID["OECD_IRLT_CHN"]
    assert money.key == "CHN.M.MABM.XDC._Z.N._Z._Z.N" and bond.key == "CHN.M.IRLT.PA._Z._Z._Z._Z.N"
    assert SERIES_CONCEPTS[("CN", "OECD_M3_CHN")] == "money_supply"
    assert SERIES_CONCEPTS[("CN", "OECD_IRLT_CHN")] == "yield_10y"
    assert SERIES_CONCEPTS[("CN", "OECD_BCI_CHN")] == "business_confidence"
    assert SERIES_CONCEPTS[("CN", "OECD_CCI_CHN")] == "consumer_sentiment"
