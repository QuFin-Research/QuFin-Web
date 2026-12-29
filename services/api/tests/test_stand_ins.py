"""Series calculated from two published ones, and the stand-ins loaded beside open gaps."""

from datetime import date

import httpx
import pytest

from app.connectors.bcb import BcbClient
from app.connectors.censtatd import parse_table
from app.connectors.datagovmy import DataGovMyClient
from app.connectors.hkma import HkmaClient
from app.connectors.scb import ScbClient
from app.connectors.sdmx import SdmxError
from app.connectors.statsnz import StatsNzClient, StatsNzError, newest_file
from app.data.ecb_country_ids import ECB_COUNTRY_SERIES
from app.data.gap_ids import BCB_BY_ID
from app.data.hk_ids import HK_BY_ID
from app.data.indicator_concepts import CONCEPTS, SERIES_CONCEPTS
from app.data.match_quality import match_of
from app.data.my_ids import MY_BY_ID
from app.data.nz_ids import NZ_BY_ID
from app.data.se_ids import SE_BY_ID
from app.data.stand_ins import STAND_INS
from app.jobs.coverage_matrix import concept_scopes
from app.jobs.ingest_ecb import SERIES as ECB_SERIES
from app.jobs.ingest_hk import hkma_observations, joined
from app.jobs.ingest_national import (
    brazil_observations,
    malaysian_observations,
    nz_observations,
    swedish_observations,
)
from app.jobs.ingest_oecd import _check_complete

START = date(1990, 1, 1)


def answering(body):
    return {
        "transport": httpx.MockTransport(lambda request: httpx.Response(200, json=body(request))),
        "sleep": lambda _s: None,
    }


def test_every_stand_in_belongs_to_its_country_alone_and_leaves_the_gap_open():
    scopes = concept_scopes()
    for s in STAND_INS:
        assert SERIES_CONCEPTS[(s.country, s.id)] == s.own_concept
        assert s.shared in CONCEPTS and scopes[s.own_concept][0] != "global"
        found = match_of(s.id)
        assert found.quality == "WEAK_PROXY" and found.note.endswith(f"proxy for {s.shared}.")


def test_monthly_changes_are_joined_into_the_index_they_make():
    rows = [{"data": "01/01/1991", "valor": "10"}, {"data": "01/02/1991", "valor": "-5"}]
    client = BcbClient(**answering(lambda _r: rows))
    got = brazil_observations(client, BCB_BY_ID["BCB_10844"], date(1991, 1, 1), date(1991, 2, 28))
    assert got == [(date(1991, 1, 1), pytest.approx(110)), (date(1991, 2, 1), pytest.approx(104.5))]
    kept = brazil_observations(client, BCB_BY_ID["BCB_4607"], date(1991, 1, 1), date(1991, 2, 28))
    assert [v for _, v in kept] == [10.0, -5.0]


def test_swedish_building_types_are_added_only_where_both_are_given():
    def body(request):
        flats = request.url.params["valueCodes[Hustyp]"] == "FLERBO"
        return {
            "size": [1, 2],
            "dimension": {"Tid": {"category": {"index": {"2026K1": 0, "2026K2": 1}}}},
            "value": [100, 200] if flats else [7, None],
        }

    client = ScbClient(**answering(body))
    got = swedish_observations(client, SE_BY_ID["SCB_HOUSING_STARTS"], START)
    assert got == [(date(2026, 1, 1), 107.0)]


def test_the_malaysian_share_is_a_percent_of_the_active_jobseekers():
    rows = [
        {"date": "2026-05-01", "unemployed_active_long": 20.0, "unemployed_active": 400.0},
        {"date": "2026-06-01", "unemployed_active_long": 21.0, "unemployed_active": None},
    ]
    client = DataGovMyClient(**answering(lambda _r: rows))
    got = malaysian_observations(client, MY_BY_ID["DOSM_LTU_SHARE"], START)
    assert got == [(date(2026, 5, 1), 5.0)]


def test_hong_kong_loans_to_companies_leave_out_loans_to_people_and_are_dated_by_quarter():
    row = {"end_of_month": "2026-09", "loan_inhk": 100.0, "misc_prof": 40.0}
    body = {"header": {"success": True}, "result": {"datasize": 1, "records": [row]}}
    client = HkmaClient(**answering(lambda _r: body))
    spec = HK_BY_ID["HKMA_BUSINESS_LOANS"]
    got = joined(spec, hkma_observations(client, spec, START), START)
    assert got == [(date(2026, 7, 1), 60.0)]


def test_a_table_may_give_its_codes_as_numbers():
    row = {"freq": "M", "sv": "S", "svDesc": "D", "VAR": 1, "period": "202609", "figure": 5}
    body = {"header": {"status": {"name": "Success"}}, "dataSet": [row, row | {"VAR": 2}]}
    assert parse_table(body, "M", "S", "D", {"VAR": "2"}) == [(date(2026, 9, 1), 5.0)]


def test_a_stats_nz_name_may_carry_text_after_its_date():
    folder = "/assets/Experimental/x/"
    page = " ".join(
        f'"{folder}na-isal-{when}-{part}.csv"'
        for when in ("march-2026-quarter", "june-2026-quarter")
        for part in ("consolidated-accounts", "institutional-sector-accounts")
    )
    stem = NZ_BY_ID["STATSNZ_HOUSEHOLD_INCOME"].file
    assert newest_file(page, stem) == (
        f"{folder}na-isal-june-2026-quarter-institutional-sector-accounts.csv"
    )
    with pytest.raises(StatsNzError):
        newest_file(page, "na-isal")


def test_the_new_zealand_share_and_the_accounts_own_column_name():
    path = "/assets/Uploads/labour-market-statistics-june-2026-quarter.csv"
    text = "Series_reference,period,value\nHLFQ.SWD3SH,2026.06,30\nHLFQ.SWD3SZ,2026.06,150\n"

    def reply(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=text if request.url.path == path else f'"{path}"')

    client = StatsNzClient(transport=httpx.MockTransport(reply), sleep=lambda _s: None)
    spec = NZ_BY_ID["STATSNZ_LTU_SHARE"]
    assert nz_observations(client, spec, None) == [(date(2026, 4, 1), 20.0)]


def test_the_ecb_loads_every_country_series_it_lists():
    assert {s.id for s in ECB_COUNTRY_SERIES} <= set(ECB_SERIES)


def test_only_the_recorded_missing_month_is_accepted_from_the_oecd():
    def months(*gone):
        return [(date(2005 + n // 12, n % 12 + 1, 1), 1.0) for n in range(24) if n not in gone]

    _check_complete("OECD_IR3_CHN", months(12))  # January 2006
    _check_complete("OECD_IR3_CHN", months())
    for series_id, gone in (("OECD_IR3_CHN", (12, 13)), ("OECD_IR3_JPN", (12,))):
        with pytest.raises(SdmxError, match="1 months missing"):
            _check_complete(series_id, months(*gone))
