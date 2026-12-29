"""Histories joined on 25 Dec 2026: Japan (Bank of Japan), Sweden's retail base year, the Fed."""

# ruff: noqa: F811

from datetime import date
from itertools import pairwise

import httpx
import pytest

from app.connectors.boj import BojClient, BojError, parse
from app.connectors.eurostat import EurostatClient
from app.data.contract_records import BREAKS, EURO_ENTRY, base_year_breaks
from app.data.gap_ids import EUROSTAT_BY_ID
from app.data.h41_history import RELEASES
from app.data.licences import licence_reason
from app.data.oecd_bop_archive import IMF_JOINS, JOINS, OLDER_QUARTERS
from app.data.producer_price_archive import JOINS as PPI_JOINS
from app.data.producer_price_archive import OLDER_MONTHS
from app.domain.changes import change_measures
from app.domain.scorecard import momentum, transform
from app.jobs import ingest_eurostat, ingest_mof
from app.jobs.ingest_fred import older_weeks
from app.stores.macro import OPEN_END, MacroStore, Vintage
from tests.test_macro_api import db_session  # noqa: F401  (fixture)


def boj_body(code="BPBP6PN9", frequency="QUARTERLY", dates=(201404, 201501), values=(3.0, 9.0)):
    return {
        "RESULTSET": [
            {
                "SERIES_CODE": code,
                "FREQUENCY": frequency,
                "VALUES": {"SURVEY_DATES": list(dates), "VALUES": list(values)},
            }
        ]
    }


def test_quarters_and_months_are_dated_by_their_first_month():
    assert parse(boj_body(), "BPBP6PN9", True) == [
        (date(2014, 10, 1), 3.0),
        (date(2015, 1, 1), 9.0),
    ]
    monthly = boj_body("X", "MONTHLY", (199511, 199512), (None, -2.0))
    assert parse(monthly, "X", False) == [(date(1995, 12, 1), -2.0)]


def test_a_missing_series_or_another_frequency_is_an_error():
    with pytest.raises(BojError):
        parse({"RESULTSET": []}, "BPBP6PN9", True)
    with pytest.raises(BojError):
        parse(boj_body(), "BPBP6PN9", False)


class Ministry:
    def iip(self, sheet, start):
        return [(date(2015, 1, 1), 5.0), (date(2015, 4, 1), 6.0)]


def test_the_ministry_wins_every_shared_quarter(db_session):
    bank = BojClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=boj_body())),
        sleep=lambda _s: None,
    )
    [result] = ingest_mof.ingest(
        Ministry(), db_session, ["MOF_IIP_NET"], today=date(2026, 12, 25), boj=bank
    )
    assert result.error is None
    store = MacroStore(db_session)
    held = [(v.period, v.value) for v in store.as_of("MOF_IIP_NET")]
    assert held == [(date(2014, 10, 1), 3.0), (date(2015, 1, 1), 5.0), (date(2015, 4, 1), 6.0)]
    source = store.get_series("MOF_IIP_NET").source_name
    assert "Bank of Japan" in (licence_reason("MOF_IIP_NET", None, source) or "")


def test_nothing_is_loaded_when_the_bank_does_not_answer(db_session):
    bank = BojClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(403)), sleep=lambda _s: None
    )
    [result] = ingest_mof.ingest(
        Ministry(), db_session, ["MOF_IIP_NET"], today=date(2026, 12, 25), boj=bank
    )
    assert result.rows is None and MacroStore(db_session).list_series() == []


def test_swedish_retail_joins_the_previous_base_without_rescaling(db_session):
    def handler(request: httpx.Request):
        months = {"I15": ["2022-12", "2023-01"], "I21": ["2023-01", "2023-02"]}
        values = {"I15": {"0": 110.0, "1": 109.9}, "I21": {"0": 95.1, "1": 93.5}}
        unit = request.url.params["unit"]
        index = {m: i for i, m in enumerate(months[unit])}
        body = {
            "id": ["freq", "time"],
            "size": [1, 2],
            "dimension": {"time": {"category": {"index": index}}},
            "value": values[unit],
        }
        return httpx.Response(200, json=body)

    client = EurostatClient(transport=httpx.MockTransport(handler), sleep=lambda _s: None)
    [result] = ingest_eurostat.ingest(
        client, db_session, ["ESTAT_RETAIL_SE"], today=date(2026, 12, 25), sleep=lambda _s: None
    )
    assert result.error is None
    held = [(v.period, v.value) for v in MacroStore(db_session).as_of("ESTAT_RETAIL_SE")]
    assert held == [(date(2022, 12, 1), 110.0), (date(2023, 1, 1), 95.1), (date(2023, 2, 1), 93.5)]


def test_no_change_is_calculated_across_a_new_base_year():
    rebased = base_year_breaks("ESTAT_RETAIL_SE")
    assert rebased == (date(2023, 1, 1),) and base_year_breaks("ESTAT_RETAIL_DE") == ()
    points = [(date(2022, m, 1), 110.0) for m in range(1, 13)]
    points += [(date(y, m, 1), 95.0) for y in (2023, 2024) for m in range(1, 13)]
    assert min(v for _, v in transform(points, "yoy")) < -10  # the false fall without the guard
    assert {v for _, v in transform(points, "yoy", rebased)} == {0.0}
    assert {v for _, v in momentum(points, "Monthly", "pct", rebased)} == {0.0}
    assert transform(points, "level", rebased) == points[12:]
    assert change_measures(points[:14], "Monthly", "pct", rebased)[0].value == 0.0
    assert [c.horizon for c in change_measures(points[:14], "Monthly", "pct", rebased)] == ["1m"]


def test_the_feds_weeks_before_fred_are_complete_and_dated_by_their_release():
    weeks = [w for w, _, _ in RELEASES]
    assert weeks[0] == date(1996, 6, 26) and weeks[-1] == date(2002, 12, 11)
    assert {(b - a).days for a, b in pairwise(weeks)} == {7}
    assert all(1 <= (released - week).days <= 7 for week, released, _ in RELEASES)
    fred = [Vintage(date(2002, 12, 11), date(2002, 12, 12), OPEN_END, 1.0)]
    older = older_weeks(fred, date(2002, 12, 1))
    assert [(v.period, v.realtime_start) for v in older] == [
        (date(2002, 12, 4), date(2002, 12, 5))  # FRED wins the shared week
    ]


def test_the_oecd_archive_covers_every_quarter_to_each_join():
    joins = JOINS | IMF_JOINS
    starts = {"CHL": 1991, "COL": 1996}  # the IMF's first year for them; 1990 for the others
    assert set(OLDER_QUARTERS) == set(joins)
    for series_id, quarters in OLDER_QUARTERS.items():
        joined, equal = joins[series_id]
        first = starts.get(series_id[-3:], 1990)
        periods = [p for p, _ in quarters]
        assert periods[0] == date(first, 1, 1) and equal >= 24
        assert len(periods) == (joined.year - first) * 4 == len(set(periods))
        assert max(periods) < joined


def test_an_older_base_year_fills_a_hole_in_the_middle_of_a_series():
    joins = [b.effective for b in BREAKS if b.series_id == "ESTAT_RETAIL_IE"]
    assert (
        joins == [date(2005, 2, 1), date(2021, 1, 1)] == list(base_year_breaks("ESTAT_RETAIL_IE"))
    )


def test_older_producer_prices_end_the_month_before_eurostats_first():
    assert set(OLDER_MONTHS) == set(PPI_JOINS)
    for series_id, months in OLDER_MONTHS.items():
        periods = [p.year * 12 + p.month for p, _ in months]
        joined = PPI_JOINS[series_id]
        assert periods == list(range(periods[0], joined.year * 12 + joined.month))
        assert all(v > 0 for _, v in months) and base_year_breaks(series_id) == (joined,)


def test_the_loader_and_the_probe_read_the_same_joined_producer_prices():
    body = {
        "id": ["freq", "time"],
        "size": [1, 2],
        "dimension": {"time": {"category": {"index": {"1995-01": 0, "1995-02": 1}}}},
        "value": {"0": 73.0, "1": 73.4},
    }
    client = EurostatClient(
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, json=body)),
        sleep=lambda _s: None,
    )
    spec = EUROSTAT_BY_ID["ESTAT_PPI_FI"]
    joined = ingest_eurostat.joined_series(client, spec, None, sleep=lambda _s: None)
    assert joined[0][0] == date(1990, 1, 1) and len(joined) == 62
    assert joined[-2:] == [(date(1995, 1, 1), 73.0), (date(1995, 2, 1), 73.4)]
    late = ingest_eurostat.joined_series(client, spec, date(1994, 12, 1), sleep=lambda _s: None)
    assert [p for p, _ in late] == [date(1994, 12, 1), date(1995, 1, 1), date(1995, 2, 1)]


def test_a_country_that_joined_the_euro_has_its_reserves_break():
    registered = {(b.series_id, b.effective) for b in BREAKS}
    assert set(EURO_ENTRY.items()) <= registered and len(EURO_ENTRY) == 17


def test_the_euro_areas_two_producer_price_measures_are_kept_apart():
    from app.data.gap_ids import EARLIER_GEO
    from app.data.indicator_concepts import SERIES_CONCEPTS

    home, total = EUROSTAT_BY_ID["ESTAT_PPI_EA21"], EUROSTAT_BY_ID["ESTAT_EA_PPI"]
    assert (home.dataset, total.dataset) == ("sts_inppd_m", "sts_inpp_m")
    assert SERIES_CONCEPTS[("EA", home.id)] == SERIES_CONCEPTS[("DE", "ESTAT_PPI_DE")]
    assert SERIES_CONCEPTS[("EA", total.id)] == "total_producer_prices"
    assert {home.id: "EA20", total.id: "EA19"} == EARLIER_GEO  # the members of the older base
    assert base_year_breaks(home.id) == base_year_breaks(total.id) == (date(2000, 1, 1),)
