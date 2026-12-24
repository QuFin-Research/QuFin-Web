"""India, served from the OECD, the IMF and FRED while its own sites cannot be read."""

from datetime import date

import pytest

from app.connectors.imf import ImfClient
from app.connectors.oecd import OecdClient
from app.connectors.sdmx import SdmxSeries
from app.data.candidates import CANDIDATES
from app.data.gap_ids import FRED_ADDITION_BY_ID, INDIA_FLOWS
from app.data.imf_flow_ids import IMF_FLOW_SERIES
from app.data.indicator_concepts import SERIES_CONCEPTS
from app.data.macro_catalog import BY_ID
from app.data.match_quality import HISTORY_NOTES, match_of
from app.data.series_units import SERIES_UNITS
from app.domain.intake import load_records
from app.jobs.probe import PROBE_SOURCES, probe, source_of

INDIA = [
    *(s.id for s in INDIA_FLOWS),
    *(s.id for s in IMF_FLOW_SERIES if s.country == "IN"),
    "XTNTVA01INM667S",
    "QINGAN770A",
]


@pytest.mark.parametrize("series_id", INDIA)
def test_each_series_is_wired_and_recorded(series_id: str) -> None:
    record = load_records()[series_id]
    assert BY_ID[series_id].country == "IN"
    assert ("IN", series_id) in SERIES_CONCEPTS
    assert series_id in SERIES_UNITS
    assert source_of(series_id) in PROBE_SOURCES
    if date.fromisoformat(record.offered_first) > date(1990, 1, 1):
        assert series_id in HISTORY_NOTES


def test_one_series_per_indicator_and_no_staged_copy() -> None:
    concepts = [SERIES_CONCEPTS[("IN", s)] for s in INDIA]
    assert len(concepts) == len(set(concepts)) == 14
    staged = {c.concept for c in CANDIDATES if c.country == "IN"}
    assert not staged & set(concepts)


def test_proxies_are_labelled() -> None:
    assert match_of("OECD_IR3_IND").quality == "CLOSE_PROXY"
    assert match_of("OECD_M3_IND").quality == "CLOSE_PROXY"
    assert "XTNTVA01INM667S" in FRED_ADDITION_BY_ID


def test_probe_reads_the_oecd_and_the_imf(monkeypatch: pytest.MonkeyPatch) -> None:
    values = [(date(2026, 1, 1), 1.0), (date(2026, 4, 1), 2.0), (date(2026, 7, 1), None)]
    found = SdmxSeries("flow", "key", "title", {}, values, {})
    for client, series_id in ((OecdClient(), "OECD_GDP_IND"), (ImfClient(), "IMF_IIP_NET_IND")):
        monkeypatch.setattr(client, "series", lambda *_: found)
        offered = probe(series_id, client)
        assert (offered.first, offered.last) == (date(2026, 1, 1), date(2026, 4, 1))
        assert offered.frequency == "Quarterly"
        assert offered.missing == []
