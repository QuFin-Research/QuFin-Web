"""New Zealand: Stats NZ's files, the joined older periods and the wiring of every series."""

import io
import zipfile
from datetime import date

import httpx
import pytest

from app.connectors.statsnz import StatsNzClient, StatsNzError, newest_file, parse_period
from app.data.candidates import CANDIDATES
from app.data.gap_ids import FRED_ADDITIONS
from app.data.imf_flow_ids import IMF_FLOW_SERIES
from app.data.indicator_concepts import SERIES_CONCEPTS
from app.data.licences import licence_reason
from app.data.macro_catalog import BY_ID
from app.data.match_quality import HISTORY_NOTES
from app.data.nz_ids import NZ_BY_ID, NZ_SERIES
from app.data.series_units import SERIES_UNITS
from app.domain.intake import load_records
from app.domain.units import classify
from app.jobs import ingest_national, older_history
from app.jobs.probe import PROBE_SOURCES, probe, source_of
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

NEW_ZEALAND = [
    *(s.id for s in NZ_SERIES),
    *(s.id for s in IMF_FLOW_SERIES if s.country == "NZ"),
    "XTNTVA01NZM667S",
    "IRLTLT01NZM156N",
    "IR3TIB01NZM156N",
    "ULQEUL01NZQ659S",
    "QNZGAN770A",
]
HEADER = "Series_reference,Period,Data_value,Suppressed,STATUS\n"
PATHS = (
    "/assets/Uploads/Retail/R-June/Download-data/retail-trade-survey-june-2026-quarter.csv",
    "/assets/Uploads/Retail/R-Sept/Download-data/retail-trade-survey-september-2026-quarter.csv",
    "/assets/Uploads/Retail/R-Old/Download-data/retail-trade-survey-december-2025-quarter.csv",
    "/assets/Uploads/Retail/R-X/Download-data/retail-trade-survey-extra-december-2026.csv",
)
PAGE = "".join(f"{{&quot;link&quot;:&quot;{p}&quot;}}".replace("/", "\\/") for p in PATHS)


def client_with(body: bytes, page: str = PAGE) -> tuple[StatsNzClient, list[str]]:
    asked: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        asked.append(request.url.path)
        if "csv-files" in request.url.path:
            return httpx.Response(200, text=page)
        return httpx.Response(200, content=body)

    return StatsNzClient(transport=httpx.MockTransport(handler), sleep=lambda _s: None), asked


def test_periods() -> None:
    assert parse_period("2026.09", "Quarterly") == date(2026, 7, 1)
    assert parse_period("2026.03", "Quarterly") == date(2026, 1, 1)
    assert parse_period("2026.1", "Monthly") == date(2026, 10, 1)  # October without its zero
    assert parse_period("2026.01", "Monthly") == date(2026, 1, 1)
    for text, frequency in (("2026.10", "Quarterly"), ("2026.13", "Monthly"), ("2026", "Monthly")):
        with pytest.raises(StatsNzError):
            parse_period(text, frequency)  # type: ignore[arg-type]


def test_the_newest_release_of_the_exact_name_is_taken() -> None:
    assert newest_file(PAGE, "retail-trade-survey") == PATHS[1]
    with pytest.raises(StatsNzError, match="lists no file"):
        newest_file(PAGE, "wholesale-trade-survey")


def test_a_provisional_release_is_read_until_the_final_one_is_out() -> None:
    folder = "/assets/Uploads/Trade/Download-data/overseas-trade-indexes-"
    june, provisional = f"{folder}june-2026-quarter.csv", f"{folder}september-2026-quarter"
    page = f'"{june}" "{provisional}-provisional.csv"'
    assert newest_file(page, "overseas-trade-indexes") == f"{provisional}-provisional.csv"
    page += f' "{provisional}.csv"'
    assert newest_file(page, "overseas-trade-indexes") == f"{provisional}.csv"


def test_a_file_is_read_once_and_empty_values_are_skipped() -> None:
    body = HEADER + "A,2026.06,1.5,,F\nA,2026.09,2.5,,F\nB,2026.09,,Y,C\nB,2026.06,7,,F\n"
    client, asked = client_with(body.encode())
    a = client.series("retail-trade-survey", "A", "Quarterly", date(2026, 7, 1))
    assert a == [(date(2026, 7, 1), 2.5)]
    b = client.series("retail-trade-survey", "B", "Quarterly")
    assert b == [(date(2026, 4, 1), 7.0)]  # the suppressed quarter is missing, not zero
    assert len(asked) == 2  # the page and one file
    with pytest.raises(StatsNzError, match="no values for C"):
        client.series("retail-trade-survey", "C", "Quarterly")


def test_the_named_csv_of_a_zip_is_read_and_a_changed_layout_is_refused() -> None:
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as z:
        z.writestr("x/lms-sep.csv", HEADER + "A,2026.09,5.7,,F\n")
        z.writestr("x/lci-sep.csv", HEADER + "A,2026.09,9,,F\n")
    client, _ = client_with(packed.getvalue())
    got = client.series("retail-trade-survey", "A", "Quarterly", None, "lms-")
    assert got == [(date(2026, 7, 1), 5.7)]
    with pytest.raises(StatsNzError, match="expected one CSV"):
        client.series("retail-trade-survey", "A", "Quarterly")
    changed, _ = client_with(b"ref,when,amount\nA,2026.09,1\n")
    with pytest.raises(StatsNzError, match="three known columns"):
        changed.series("retail-trade-survey", "A", "Quarterly")


@pytest.mark.parametrize("series_id", NEW_ZEALAND)
def test_each_series_is_wired_and_recorded(series_id: str) -> None:
    record = load_records()[series_id]
    assert BY_ID[series_id].country == "NZ"
    assert ("NZ", series_id) in SERIES_CONCEPTS
    assert series_id in SERIES_UNITS
    assert source_of(series_id) in PROBE_SOURCES
    if date.fromisoformat(record.offered_first) > date(1990, 1, 1):
        assert series_id in HISTORY_NOTES


def test_one_series_per_indicator() -> None:
    concepts = [SERIES_CONCEPTS[("NZ", s)] for s in NEW_ZEALAND]
    assert len(concepts) == len(set(concepts)) == 29
    assert not {c.concept for c in CANDIDATES if c.country == "NZ"} & set(concepts)
    assert "OECD_GDP_NZL" not in BY_ID  # replaced by the producer's own (rule 16)


def test_a_published_growth_rate_is_not_changed_again() -> None:
    entry = BY_ID["ULQEUL01NZQ659S"]
    assert entry.published_as_change and entry.change == "diff"
    assert sum(a.published_as_change for a in FRED_ADDITIONS) == 1


def test_older_periods_end_where_the_present_source_begins(
    db_session,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert older_history.older_from_fred("STATSNZ_EMPLOYMENT") == []  # no older copy, no request
    assert older_history.older_from_fred("STATSNZ_RETAIL_SALES", date(2000, 1, 1)) == []
    spec = NZ_BY_ID["STATSNZ_RETAIL_SALES"]
    body = HEADER + f"{spec.reference},1995.09,9111.1,,F\n{spec.reference},1995.12,9112.4,,F\n"
    client, _ = client_with(body.encode())
    monkeypatch.setattr("app.stores.macro.MacroStore._admit", lambda *_a, **_k: None, raising=True)
    [result] = ingest_national.ingest_statsnz(
        client,
        db_session,
        [spec.id],
        today=date(2026, 12, 24),
        older=lambda *_: [(date(1995, 4, 1), 9141.0)],
    )
    assert (result.error, result.rows) == (None, 3)
    held = MacroStore(db_session).as_of(spec.id, date(2026, 12, 24))
    assert [o.value for o in held] == [9141.0, 9111.1, 9112.4]


def test_probe_reads_stats_nz() -> None:
    spec = NZ_BY_ID["STATSNZ_RETAIL_VOLUME"]
    body = HEADER + f"{spec.reference},2026.06,1,,F\n{spec.reference},2026.09,2,,F\n"
    offered = probe(spec.id, client_with(body.encode())[0])
    assert (offered.first, offered.last) == (date(2026, 4, 1), date(2026, 7, 1))
    assert offered.missing == []


def test_stats_nz_needs_no_commercial_licence() -> None:
    assert licence_reason("STATSNZ_REAL_GDP", "Stats NZ", "Stats NZ") is None


def test_units_as_fred_words_them() -> None:
    share = classify("Percentage of GDP", "NZ", "fred")
    assert share == classify("Percent of GDP", "NZ", "bis")
    assert classify("Growth rate same period previous year", "NZ").kind == "rate_percent"
