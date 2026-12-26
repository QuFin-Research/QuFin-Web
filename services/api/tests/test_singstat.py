"""SingStat Table Builder connector and ingest: parsing, refusal stop, dating, catalog."""

# Fixtures imported from test_macro_api are used by name, which ruff reads as redefinition.
# ruff: noqa: F811

from datetime import date

import httpx
import pytest

from app.connectors.base import USER_AGENT
from app.connectors.singstat import (
    REPLY_LIMIT,
    SingStatClient,
    SingStatError,
    parse_period,
    parse_quarter,
)
from app.data.gap_ids import HISTORY_START, SINGSTAT_BY_ID
from app.data.macro_catalog import BY_ID
from app.data.national_calendar import singapore_quarterly_release
from app.data.sg_ids import SG_BY_ID, SG_SERIES
from app.jobs import ingest_national, publish
from app.jobs.ingest_fred import stale_series
from app.stores.macro import MacroSeriesRow, MacroStore, SeriesMeta
from app.stores.source_decisions import SourceStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)


def sg_client(*replies):
    """A client answering each request with the next reply; the requests made are kept."""
    asked, queue = [], list(replies)

    def handler(request):
        asked.append((request.url.path.rsplit("/", 1)[1], request.url.params["seriesNoORrowNo"]))
        return httpx.Response(200, json=table(queue.pop(0)))

    return client_for(handler), asked


def table(rows):
    return {"Data": {"title": "Unemployment", "row": rows}}


def row(no, *columns):
    return {
        "seriesNo": no,
        "rowText": f"series {no}",
        "uoM": "Per Cent",
        "columns": [{"key": k, "value": v} for k, v in columns],
    }


def client_for(handler):
    return SingStatClient(transport=httpx.MockTransport(handler), sleep=lambda _s: None)


def test_quarters_are_read_as_their_first_day():
    assert parse_quarter("2026 3Q") == date(2026, 7, 1)
    assert parse_quarter("1992 1Q") == date(1992, 1, 1)
    with pytest.raises(SingStatError):
        parse_quarter("2026")


def test_months_are_read_as_their_first_day():
    assert parse_period("2026 Nov") == date(2026, 11, 1)
    assert parse_period("2026 3Q") == date(2026, 7, 1)
    for bad in ("2026 Nev", "2026"):
        with pytest.raises(SingStatError):
            parse_period(bad)


def test_one_row_is_asked_for_and_a_reply_at_the_limit_is_an_error():
    client, asked = sg_client(
        [row("1.1", ("2026 Oct", "5.0"), ("2026 Nov", "na"))],
        [row("1.1", *[("2026 Oct", "5.0")] * REPLY_LIMIT)],
    )
    assert client.series("M060171", "1.1") == [(date(2026, 10, 1), 5.0)]
    assert asked == [("M060171", "1.1")]
    with pytest.raises(SingStatError, match="cut off"):
        client.series("M060171", "1.1")


def test_a_discontinued_table_comes_first_and_the_current_one_wins():
    client, asked = sg_client(
        [row("1", ("2021 Jun", "743"), ("2021 Jul", "0"))], [row("1", ("2021 Jul", "723"))]
    )
    got = ingest_national.singapore_observations(client, SG_BY_ID["SINGSTAT_M3"])
    assert got == [(date(2021, 6, 1), 743.0), (date(2021, 7, 1), 723.0)]
    assert asked == [("M920281", "1"), ("M701111", "1")]


def test_a_release_is_never_dated_on_a_weekend_and_never_early():
    gdp = SG_BY_ID["SINGSTAT_REAL_GDP"]  # (4, 28): 2026 Q3 is dated 28 Nov, a Saturday
    assert ingest_national.sg_release(gdp, date(2026, 7, 1)) == date(2026, 11, 30)
    cpi = SG_BY_ID["SINGSTAT_CPI"]
    assert ingest_national.sg_release(cpi, date(2026, 12, 1)) == date(2027, 1, 26)


def test_every_singapore_series_is_in_the_catalog_once():
    assert len({(s.table, s.row) for s in SG_SERIES}) == len(SG_SERIES)
    assert len({s.concept for s in SG_SERIES}) == len(SG_SERIES)
    assert all(BY_ID[s.id].source == "singstat" and BY_ID[s.id].country == "SG" for s in SG_SERIES)
    assert "IMF_CPI_SGP" not in BY_ID  # one source per pair (rule 16)


def test_the_wanted_row_is_read_from_the_start_and_blanks_are_skipped():
    seen = []

    def handler(request):
        seen.append((request.url.path, request.headers["user-agent"]))
        return httpx.Response(
            200,
            json=table(
                [
                    row("1", ("2024 4Q", "2.0"), ("2025 1Q", ""), ("2025 2Q", "2.1")),
                    row("2", ("2025 2Q", "9.9")),
                ]
            ),
        )

    data = client_for(handler).series("M182342", "1", date(2025, 1, 1))
    assert data == [(date(2025, 4, 1), 2.1)]
    assert seen == [("/api/table/tabledata/M182342", USER_AGENT)]


def test_a_missing_row_an_empty_row_or_a_bad_table_id_is_an_error():
    ok = httpx.Response(200, json=table([row("1", ("2025 1Q", ""))]))
    with pytest.raises(SingStatError, match="no series 9"):
        client_for(lambda r: ok).series("M182342", "9")
    with pytest.raises(SingStatError, match="no observations"):
        client_for(lambda r: ok).series("M182342", "1")
    with pytest.raises(SingStatError):
        client_for(lambda r: ok).series("../x", "1")


def test_after_a_refusal_the_client_stops_asking_for_the_run():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(429, headers={"Retry-After": "1"})

    client = client_for(handler)
    with pytest.raises(SingStatError):
        client.series("M182342", "1")
    first = len(calls)
    with pytest.raises(SingStatError, match="not asking again"):
        client.series("M182342", "1")
    assert len(calls) == first


def test_a_quarter_is_dated_the_last_weekday_of_the_month_after_it_ends():
    assert singapore_quarterly_release(date(2026, 7, 1)) == date(2026, 10, 30)


def test_the_catalog_declares_the_series_from_1990():
    spec = SINGSTAT_BY_ID["SINGSTAT_UNE"]
    entry = BY_ID[spec.id]
    assert entry.source == "singstat" and entry.country == "SG"
    assert entry.history_start == HISTORY_START and spec.concept == "unemployment_rate"
    assert spec.table == "M182342" and spec.series_no == "1"


def test_ingest_stores_quarters_dated_by_the_rule(db_session):
    results = ingest_national.ingest_singstat(
        client_for(
            lambda r: httpx.Response(
                200, json=table([row("1", ("2026 2Q", "2.0"), ("2026 3Q", "1.9"))])
            )
        ),
        db_session,
        ["SINGSTAT_UNE", "NOT_SS"],
        today=date(2026, 11, 13),
        sleep=lambda _s: None,
    )
    by_id = {r.series_id: r for r in results}
    assert by_id["SINGSTAT_UNE"].rows == 2
    assert by_id["NOT_SS"].error == "not a SingStat series in the catalog"
    store = MacroStore(db_session)
    seen = {v.period: v.realtime_start for v in store.as_of("SINGSTAT_UNE", date(2026, 11, 13))}
    assert seen[date(2026, 7, 1)] == date(2026, 10, 30)
    assert store.get_series("SINGSTAT_UNE").frequency == "Quarterly"


def test_publishing_a_replacement_retires_the_old_series_and_keeps_its_history(
    db_session, monkeypatch
):
    old = SeriesMeta(
        id="BIS_SPP_SG",
        source="bis",
        title="Residential property prices",
        units="Index, 2010=100",
        frequency="Quarterly",
        seasonal_adjustment="Not Seasonally Adjusted",
        country="SG",
        dimension="housing",
        last_updated=None,
    )
    store = MacroStore(db_session)
    store.record_latest(
        old,
        [  # the same index on another base, from 1998 to 2026 Q2, as the BIS serves it
            (date(y, 3 * q - 2, 1), (100 + y - 1990 + q / 10) * 0.75259)
            for y in range(1998, 2027)
            for q in (1, 2, 3, 4)
            if (y, q) <= (2026, 2)
        ],
        singapore_quarterly_release,
        date(2026, 12, 24),
    )
    db_session.get(MacroSeriesRow, "BIS_SPP_SG").lifecycle = "live"
    db_session.get(
        MacroSeriesRow, "BIS_SPP_SG"
    ).canonical_code = "SGP.HOUSING.RESIDENTIAL_PROPERTY_PRICES.Q.NSA"
    db_session.commit()
    quarters = [
        (f"{y} {q}Q", str(100 + y - 1990 + q / 10)) for y in range(1990, 2027) for q in (1, 2, 3, 4)
    ]
    client, _ = sg_client([row("1", *quarters[:-1])])
    today = date(2026, 12, 24)
    done = ingest_national.ingest_singstat(
        client, db_session, ["SINGSTAT_HOME_PRICES"], today=today, sleep=lambda _s: None
    )
    assert done[0].error is None

    with monkeypatch.context() as patch:  # no reviewed decision: the old series is not touched
        patch.setattr(publish, "BASELINE", ())
        refused = publish.publish(db_session, "SINGSTAT_HOME_PRICES", today)
        assert any("BIS_SPP_SG" in p or "holds the code" in p for p in refused.problems)
        assert db_session.get(MacroSeriesRow, "BIS_SPP_SG").lifecycle == "live"

    stored = db_session.get(MacroSeriesRow, "SINGSTAT_HOME_PRICES")
    units, stored.units = stored.units, "Percentage of widgets"  # not the declared unit
    refused = publish.publish(db_session, "SINGSTAT_HOME_PRICES", today)
    assert any("not the declared" in p for p in refused.problems)
    assert stored.lifecycle == "staged"
    stored.units = units

    assert publish.publish(db_session, "SINGSTAT_HOME_PRICES", today).problems == []
    db_session.expire_all()
    before = db_session.get(MacroSeriesRow, "BIS_SPP_SG")
    after = db_session.get(MacroSeriesRow, "SINGSTAT_HOME_PRICES")
    assert (before.lifecycle, before.canonical_code, before.retired_on) == ("retired", None, today)
    assert after.lifecycle == "live"
    assert after.canonical_code == "SGP.HOUSING.RESIDENTIAL_PROPERTY_PRICES.Q.NSA"
    assert len(store.as_of("BIS_SPP_SG", today)) == 114  # kept, not deleted
    assert "BIS_SPP_SG" not in stale_series(store)  # and never pruned
    history = SourceStore(db_session).history("SG", "residential_property_prices")
    assert [d.series_id for d in history] == ["BIS_SPP_SG", "SINGSTAT_HOME_PRICES"]
