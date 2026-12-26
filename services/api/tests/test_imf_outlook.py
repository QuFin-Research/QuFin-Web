"""The IMF's yearly outlook: a forecast is never stored, and a zero for "no figure" is not one."""

from datetime import date

import httpx
import pytest

from app.connectors.imf import ImfClient
from app.connectors.sdmx import SdmxError
from app.data.contract_records import BREAKS
from app.data.imf_flow_ids import IMF_FLOW_BY_ID
from app.data.imf_outlook_archive import OLDER_YEARS
from app.data.imf_outlook_ids import (
    AREAS,
    BALANCE_START,
    COVERS,
    DEBT_START,
    HELD_BACK,
    OUTLOOK_IDS,
    last_actual_year,
    outlook_release,
)
from app.data.licences import licence_reason
from app.data.macro_catalog import CATALOG
from app.data.match_quality import HISTORY_NOTES
from app.jobs.ingest_imf import flow_observations

HEAD = "<?xml version='1.0'?><m:Data xmlns:m='urn:m' xmlns:n='urn:n'><m:DataSet>"


def _client(area, indicator, mark, values, seen=None):
    group = f"<n:Group COUNTRY='{area}' INDICATOR='{indicator}' "
    group += f"LATEST_ACTUAL_ANNUAL_DATA='{mark}'/>" if mark else "/>"
    obs = "".join(f"<Obs TIME_PERIOD='{y}' OBS_VALUE='{v}'/>" for y, v in values.items())
    body = (
        f"{HEAD}{group}<Series COUNTRY='{area}' INDICATOR='{indicator}'>{obs}"
        "<Obs TIME_PERIOD='1979'/></Series></m:DataSet></m:Data>"
    )

    def handler(request):
        if seen is not None:
            seen.append(request.url.path)
        return httpx.Response(200, content=body.encode())

    return ImfClient(transport=httpx.MockTransport(handler), sleep=lambda _s: None)


def _years(client, series_id, start=None):
    return [p.year for p, _ in flow_observations(client, IMF_FLOW_BY_ID[series_id], start)]


def test_forecasts_are_cut_at_the_last_actual_year():
    seen = []
    client = _client("GBR", "GGXWDG_NGDP", "2025", {2024: 100, 2025: 102, 2026: 103}, seen)
    assert _years(client, "IMF_GOVDEBTGDP_GBR") == [2024, 2025]
    assert _years(client, "IMF_GOVDEBTGDP_GBR", date(2025, 1, 1)) == [2025]
    assert len(seen) == 1  # every series is read from one reply


def test_a_series_without_a_last_actual_year_is_refused():
    client = _client("GBR", "GGXCNL", None, {2024: -1, 2026: -2})
    with pytest.raises(SdmxError, match="no last actual year"):
        _years(client, "IMF_GOVBAL_GBR")


def test_fiscal_years_are_read_the_way_the_imf_files_them():
    assert last_actual_year("IND", "FY2024/25") == 2024
    assert last_actual_year("EGY", "FY2024/25") == 2025
    assert last_actual_year("GBR", "2025") == 2025


def test_zeros_before_the_first_figure_are_not_figures():
    client = _client("COG", "GGXWDG", "2025", {1998: 0, 1999: 0, 2000: 5, 2001: 0, 2002: 6})
    assert _years(client, "IMF_GOVDEBT_COG") == [2000, 2001, 2002]


def test_a_page_that_is_not_the_expected_xml_is_an_error():
    client = ImfClient(
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, content=b"<html><p></html>")),
        sleep=lambda _s: None,
    )
    with pytest.raises(SdmxError, match="not the expected XML"):
        _years(client, "IMF_GOVDEBT_COG")


def test_a_year_is_dated_when_its_edition_was_out():
    assert outlook_release("GBR", date(2025, 1, 1)) == date(2026, 10, 30)
    assert outlook_release("JPN", date(2024, 1, 1)) == date(2026, 4, 30)
    assert outlook_release("LIE", date(2024, 1, 1)) == date(2026, 10, 30)


def test_each_country_has_one_source_per_measure_and_the_licence_tag():
    assert len(OUTLOOK_IDS) == 185 and "IMF_GOVBALGDP_SRB" not in OUTLOOK_IDS
    assert set(COVERS) == set(AREAS)
    concepts = {(IMF_FLOW_BY_ID[i].country, IMF_FLOW_BY_ID[i].concept) for i in OUTLOOK_IDS}
    others = {
        (s.country, IMF_FLOW_BY_ID[s.id].concept)
        for s in CATALOG
        if s.id in IMF_FLOW_BY_ID and s.id not in OUTLOOK_IDS
    }
    assert len(concepts) == 185 and not concepts & others
    assert licence_reason("IMF_GOVDEBT_GBR", "International Monetary Fund", None)


def test_series_with_an_unexplained_jump_are_not_loaded():
    for key, area in HELD_BACK:
        assert not {f"IMF_{key}_{area}", f"IMF_{key}GDP_{area}"} & set(OUTLOOK_IDS)


def test_late_starts_and_stated_breaks_are_recorded():
    for series_id, (key, area) in OUTLOOK_IDS.items():
        start = (DEBT_START if key.startswith("GOVDEBT") else BALANCE_START).get(area)
        if series_id in OLDER_YEARS:
            years = [p.year for p, _ in OLDER_YEARS[series_id]]
            assert start and years == list(range(years[0], start))  # up to the join, no hole
            start = years[0] if years[0] > 1990 else None
        note = HISTORY_NOTES.get(series_id, "")
        assert note.startswith(f"Starts {start}:") if start else not note
    mexico = [b.effective for b in BREAKS if b.series_id == "IMF_GOVBAL_MEX"]
    assert mexico == [date(2008, 1, 1)]
