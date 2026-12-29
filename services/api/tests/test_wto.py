"""WTO connector and ingest: identification, parsing, refusal stop, dating and scope."""

# Fixtures imported from test_macro_api are used by name, which ruff reads as redefinition.
# ruff: noqa: F811

import json
from datetime import date

import httpx
import pytest

from app.connectors.base import USER_AGENT
from app.connectors.wto import KEY_HEADER, WtoClient, WtoError
from app.data.gap_ids import EUROSTAT_SERIES
from app.data.licences import licence_reason
from app.data.match_quality import HISTORY_NOTES, match_of
from app.data.release_times import release_day
from app.data.wto_calendar import tariff_release, volume_release
from app.data.wto_ids import (
    ESTIMATED,
    EUROPEAN_UNION,
    NOT_LOADED_TARIFFS,
    NOT_LOADED_VOLUMES,
    PRODUCER_VOLUMES,
    TARIFF_ECONOMIES,
    VOLUME_ECONOMIES,
    WAITING_VOLUMES,
    WTO_BY_ID,
    WTO_SERIES,
)
from app.jobs import ingest_wto, probe
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

START = date(1990, 1, 1)
EU_MEMBERS = set(
    [
        "AUT",
        "BEL",
        "BGR",
        "CYP",
        "CZE",
        "DEU",
        "DNK",
        "ESP",
        "EST",
        "FIN",
        "FRA",
        "GRC",
        "HRV",
        "HUN",
        "IRL",
        "ITA",
        "LTU",
        "LUX",
        "LVA",
        "MLT",
        "NLD",
        "POL",
        "PRT",
        "ROU",
        "SVK",
        "SVN",
        "SWE",
    ]
)


def row(reporter, year, period, value, partner="000"):
    return {
        "ReportingEconomyCode": reporter,
        "PartnerEconomyCode": partner,
        "Year": year,
        "PeriodCode": period,
        "Value": value,
    }


def client_for(handler, **kwargs):
    return WtoClient(
        "secret-key", transport=httpx.MockTransport(handler), sleep=lambda _s: None, **kwargs
    )


def replying(rows):
    return lambda _request: httpx.Response(200, json={"Dataset": rows})


def test_quarters_and_years_are_read_in_order_and_empty_values_are_skipped():
    client = client_for(
        replying(
            [row("840", 2026, "Q3", 3.0), row("840", 2026, "Q1", 1.0), row("840", 2026, "Q2", None)]
        )
    )
    data = client.indicator("ITS_MTP_QXVSA", ["840", "124"], START)
    assert data == {"840": [(date(2026, 1, 1), 1.0), (date(2026, 7, 1), 3.0)], "124": []}
    yearly = client_for(replying([row("840", 2025, "A", 3.3, None)]))
    assert yearly.indicator("TP_A_0010", ["840"], START)["840"] == [(date(2025, 1, 1), 3.3)]


def test_only_trade_with_the_world_counts():
    rows = [row("918", 2026, "Q1", 1.0), row("918", 2026, "Q1", 9.0, "EUT")]
    data = client_for(replying(rows)).indicator("ITS_MTP_QXVSA", ["918"], START)
    assert data["918"] == [(date(2026, 1, 1), 1.0)]


def test_two_values_for_one_period_or_an_unknown_period_stop_the_load():
    twice = [row("840", 2026, "Q1", 1.0), row("840", 2026, "Q1", 2.0)]
    for rows in (twice, [row("840", 2026, "M01", 1.0)]):
        with pytest.raises(WtoError):
            client_for(replying(rows)).indicator("ITS_MTP_QXVSA", ["840"], START)


def test_a_reply_that_is_not_utf8_is_still_read():
    body = json.dumps({"Dataset": [{**row("792", 2026, "Q1", 5.0), "ReportingEconomy": "T@rkiye"}]})
    raw = body.encode().replace(b"@", b"\xfc")
    client = client_for(lambda _r: httpx.Response(200, content=raw))
    assert client.indicator("ITS_MTP_QXVSA", ["792"], START)["792"] == [(date(2026, 1, 1), 5.0)]


def test_the_key_travels_in_a_header_and_the_client_names_itself():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={"Dataset": []})

    client_for(handler).indicator("TP_A_0010", ["840"], START)
    assert seen[0].headers[KEY_HEADER] == "secret-key"
    assert seen[0].headers["user-agent"] == USER_AGENT
    assert "secret-key" not in str(seen[0].url)


def test_the_client_stops_after_a_refusal():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(403, json={"message": "no"})

    client = client_for(handler)
    for _ in range(2):
        with pytest.raises(WtoError):
            client.indicator("TP_A_0010", ["840"], START)
    assert len(calls) == 1


def test_requests_keep_inside_one_a_second():
    assert WtoClient.min_interval > 1


def test_probing_every_series_of_an_indicator_asks_the_wto_once():
    calls = []

    def handler(request):
        calls.append(request)
        codes = request.url.params["r"].split(",")
        return httpx.Response(200, json={"Dataset": [row(c, 2005, "Q1", 100.0) for c in codes]})

    client = client_for(handler)
    exports = [s for s in WTO_BY_ID if s.startswith("WTO_EXPORT_VOLUME_")]
    assert len(exports) == 20
    for series_id in exports:
        assert probe.source_of(series_id) == "wto"
        got = probe.probe(series_id, client)
        assert (got.first, got.frequency) == (date(2005, 1, 1), "Quarterly")
    assert len(calls) == 1


def test_a_release_is_the_last_day_of_the_update_month_and_after_its_period():
    days = [volume_release(date(2026, m, 1)) for m in (1, 4, 7, 10)]
    assert days == [date(2026, 6, 30), date(2026, 9, 30), date(2026, 12, 31), date(2027, 4, 30)]
    assert tariff_release(date(2025, 1, 1)) == date(2026, 7, 31)
    assert release_day("WTO_IMPORT_VOLUME_US", "wto", date(2026, 7, 1)) is None  # not an id
    assert release_day("WTO_IMPORT_VOLUME_IND", "wto", date(2026, 7, 1)) == date(2026, 12, 31)
    assert release_day("WTO_TARIFF_USA", "wto", date(2025, 1, 1)) == date(2026, 7, 31)


def test_a_volume_its_producer_publishes_is_not_taken_from_the_wto():
    volumes = {w.iso3 for w in WTO_SERIES if w.indicator.frequency == "Quarterly"}
    assert not volumes & (PRODUCER_VOLUMES | WAITING_VOLUMES)
    assert volumes == set(VOLUME_ECONOMIES) - PRODUCER_VOLUMES - WAITING_VOLUMES
    assert "WTO_EXPORT_VOLUME_KOR" in WTO_BY_ID  # the Bank of Korea gives no key abroad


def test_eurostat_economies_and_unexplained_series_are_not_taken():
    assert not set(VOLUME_ECONOMIES) & (EU_MEMBERS | {"EMU"} | set(NOT_LOADED_VOLUMES))
    assert not set(TARIFF_ECONOMIES) & (EU_MEMBERS | set(NOT_LOADED_TARIFFS))
    assert WTO_BY_ID["WTO_TARIFF_EMU"].reporter == EUROPEAN_UNION
    held = {(e.concept, e.country) for e in EUROSTAT_SERIES}
    assert not {(w.indicator.concept, w.iso2) for w in WTO_SERIES} & held


def test_every_series_shows_its_late_start_its_licence_and_whether_it_is_an_estimate():
    assert set(VOLUME_ECONOMIES) >= ESTIMATED
    for w in WTO_SERIES:
        assert w.id in HISTORY_NOTES
        assert "commercial" in (licence_reason(w.id, "World Trade Organization", None) or "")
        if w.indicator.frequency == "Quarterly":
            expected = "CLOSE_PROXY" if w.iso3 in ESTIMATED else "DIRECT"
            assert match_of(w.id).quality == expected


def test_values_are_stored_as_published_and_a_failed_request_names_every_series(
    db_session, monkeypatch
):
    monkeypatch.setattr("app.domain.admission.needs_record", lambda _sid: False)
    quarters = [(y, q) for y in range(2005, 2027) for q in (1, 2, 3, 4) if (y, q) <= (2026, 3)]
    rows = [row("356", y, f"Q{q}", 100.0 + i / 10) for i, (y, q) in enumerate(quarters)]
    [done] = ingest_wto.ingest(
        client_for(replying(rows)), db_session, ["WTO_EXPORT_VOLUME_IND"], today=date(2026, 12, 29)
    )
    assert (done.error, done.rows) == (None, len(rows))
    stored = MacroStore(db_session).as_of("WTO_EXPORT_VOLUME_IND")
    assert [o.value for o in stored] == [r["Value"] for r in rows]
    broken = client_for(lambda _r: httpx.Response(400, json={"title": "no"}))
    failed = ingest_wto.ingest(broken, db_session, ["WTO_TARIFF_USA", "WTO_TARIFF_JPN", "X"])
    assert {r.series_id for r in failed if r.error} == {"WTO_TARIFF_USA", "WTO_TARIFF_JPN", "X"}
