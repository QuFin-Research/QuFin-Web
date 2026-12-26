"""The 20 main currencies' missing indicators, filled on 26 Dec 2026."""

from datetime import date

import httpx
import pytest

from app.connectors.imf import ImfClient
from app.connectors.oecd import OecdClient
from app.connectors.ons import OnsClient
from app.connectors.sdmx import SdmxSeries
from app.data.candidates import CANDIDATES
from app.data.contract_records import BREAKS
from app.data.gap_ids import FX_FLOWS
from app.data.imf_flow_ids import IMF_FLOW_BY_ID, IMF_FLOW_SERIES
from app.data.indicator_concepts import SERIES_CONCEPTS
from app.data.licences import PENDING_SERIES
from app.data.macro_catalog import BY_ID
from app.data.match_quality import HISTORY_NOTES, match_of
from app.data.series_units import SERIES_UNITS
from app.domain.intake import load_records
from app.jobs.ingest_imf import flow_observations
from app.jobs.probe import PROBE_SOURCES, probe, source_of

IMF_AREAS = {"CH", "CN", "HK", "KR", "MX", "BR", "ZA", "MY", "NO"}
NEW = [
    *(s.id for s in FX_FLOWS),
    *(s.id for s in IMF_FLOW_SERIES if s.country in IMF_AREAS),
    "ONS_MGRZ",
    "ONS_GB7S",
    "RIKSBANK_TB_3M",
]


@pytest.mark.parametrize("series_id", NEW)
def test_each_series_is_wired_and_recorded(series_id: str) -> None:
    record = load_records()[series_id]
    country = BY_ID[series_id].country
    assert (country, series_id) in SERIES_CONCEPTS
    assert series_id in SERIES_UNITS
    assert source_of(series_id) in PROBE_SOURCES
    if date.fromisoformat(record.offered_first) > date(1990, 1, 1):
        assert series_id in HISTORY_NOTES


def test_one_series_per_indicator_and_no_staged_copy() -> None:
    pairs = [(BY_ID[s].country, SERIES_CONCEPTS[(BY_ID[s].country, s)]) for s in NEW]
    assert len(pairs) == len(set(pairs))
    assert not {(c.country, c.concept) for c in CANDIDATES} & set(pairs)


def test_proxies_and_licences_are_labelled() -> None:
    assert match_of("OECD_IP_ZAF").quality == "CLOSE_PROXY"
    assert match_of("OECD_M3_JPN").quality == "CLOSE_PROXY"
    assert "Refinitiv" in PENDING_SERIES["RIKSBANK_TB_3M"]


def test_the_survey_change_in_south_africa_is_a_break() -> None:
    assert ("IMF_EMPLOYMENT_ZAF", date(2008, 1, 1)) in {(b.series_id, b.effective) for b in BREAKS}


def test_probe_leaves_out_single_swiss_quarters(monkeypatch: pytest.MonkeyPatch) -> None:
    values = [(date(2008, 4, 1), 3.4), (date(2009, 4, 1), 4.1)]
    values += [(date(2010, 1, 1), 5.1), (date(2010, 4, 1), 4.6)]
    found = SdmxSeries("flow", "key", "title", {}, values, {})
    client = OecdClient()
    monkeypatch.setattr(client, "series", lambda *_: found)
    offered = probe("OECD_UNEMPLOYMENT_CHE", client)
    assert offered.first == date(2010, 1, 1)
    assert offered.missing == []


def test_probe_reads_the_ons() -> None:
    body = {"months": [{"date": "2026 SEP", "value": "1"}, {"date": "2026 OCT", "value": "2"}]}
    client = OnsClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=body)))
    offered = probe("ONS_MGRZ", client)
    assert (offered.first, offered.last) == (date(2026, 9, 1), date(2026, 10, 1))


def test_reserves_take_off_gold_and_add_only_unbroken_older_months(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def series(_flow: str, key: str, _start: date | None) -> SdmxSeries:
        if "RXF11" in key:
            values = [(date(1999, 9, 1), 1.0), (date(1999, 12, 1), 2.0), (date(2000, 1, 1), 3.0)]
        elif "IRFCL56" in key:
            values = [(date(2000, 2, 1), 4.0)]
        else:
            values = [(date(2000, 2, 1), 10.0), (date(2000, 3, 1), 11.0)]
        return SdmxSeries("flow", key, "title", {}, values, {})

    client = ImfClient()
    monkeypatch.setattr(client, "series", series)
    assert flow_observations(client, IMF_FLOW_BY_ID["IMF_RESERVES_XGOLD_HKG"], None) == [
        (date(1999, 12, 1), 2.0),
        (date(2000, 1, 1), 3.0),
        (date(2000, 2, 1), 6.0),
    ]
