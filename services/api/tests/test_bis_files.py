"""The BIS's download files answer like its API."""

import io
import zipfile
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest

from app.connectors.bis_files import BisFileClient, BisOutageClient
from app.connectors.sdmx import SdmxError
from app.data.bis_ids import MEASURES
from app.data.indicator_concepts import SERIES_CONCEPTS
from app.data.match_quality import match_of
from app.jobs import ingest_bis
from app.jobs.probe import probe
from app.stores.macro import MacroSeriesRow, MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

HEADER = (
    "STRUCTURE,STRUCTURE_ID,ACTION,FREQ:Frequency,REF_AREA:Reference area,"
    "STO:Stocks, Transactions, Other Flows,TIME_PERIOD:Time period,OBS_VALUE:Observation value,"
    "TITLE:Title,UNIT_MULT:Unit multiplier\n"
)


def line(area: str, sto: str, period: str, value: str) -> str:
    return (
        f"dataflow,BIS:X(1.0): X,I,Q: Quarterly,{area},{sto},{period},{value},"
        f'"Debt, all maturities",9: Billions\n'
    )


ROWS = (
    line("IN: India", "LE: Stocks", "2026-Q2", "1397.8")
    + line("IN: India", "LE: Stocks", "2026-Q1", "NaN")
    + line("IN: India", "LE: Stocks", "2025-Q4", "1300")
    + line("IN: India", "F: Flows", "2026-Q2", "9")
    + line("NZ: New Zealand", "LE: Stocks", "2026-Q2", "129.9").rstrip("\n")  # no last newline
)


def client_for(text: str, asked: list[str] | None = None) -> BisFileClient:
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as z:
        z.writestr("WS_X_csv_flat.csv", text)

    def handler(request: httpx.Request) -> httpx.Response:
        if asked is not None:
            asked.append(request.url.path)
        return httpx.Response(200, content=packed.getvalue())

    return BisFileClient(transport=httpx.MockTransport(handler), sleep=lambda _s: None)


def test_a_key_selects_its_series_and_the_file_is_read_once() -> None:
    asked: list[str] = []
    with client_for(HEADER + ROWS, asked) as client:
        found = {s.dimensions["REF_AREA"]: s for s in client.many("WS_X", "Q.IN+NZ.LE")}
        assert set(found) == {"IN", "NZ"}
        india = found["IN"]
        assert india.observations == [
            (date(2025, 10, 1), 1300.0),
            (date(2026, 1, 1), None),
            (date(2026, 4, 1), 1397.8),
        ]
        assert india.attributes["UNIT_MULT"] == "Billions"  # as the API states it
        assert india.title == "Debt, all maturities"
        [late] = client.many("WS_X", "Q.IN.LE", date(2026, 1, 1))
        assert len(late.observations) == 2
        assert len(client.many("WS_X", "Q.IN.*")) == 2
    assert asked == ["/static/bulk/WS_X_csv_flat.zip"]


def test_a_wrong_key_or_a_changed_file_is_refused() -> None:
    with client_for(HEADER + ROWS) as client:
        with pytest.raises(SdmxError, match="3 dimensions"):
            client.many("WS_X", "Q.IN")
        with pytest.raises(SdmxError, match="name the economies"):
            client.many("WS_X", "Q.*.LE")
    with client_for("A,B,C\n1,2,3\n") as client, pytest.raises(SdmxError, match="known columns"):
        client.many("WS_X", "Q.IN.LE")


def test_central_government_securities_are_wired_and_probed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    measure = MEASURES["DSSCG"]
    assert measure.areas == ("IN", "NZ") and set(dict(measure.parts)) == {"IN", "NZ"}
    client = client_for(HEADER + ROWS)
    keys: list[str] = []
    answer = client.many("WS_X", "Q.NZ.LE")

    def many(_flow: str, key: str, *_rest: object) -> list:
        keys.append(key)
        return answer

    monkeypatch.setattr(client, "many", many)
    for area in measure.areas:
        assert SERIES_CONCEPTS[(area, f"BIS_DSSCG_{area}")] == "government_debt_securities"
        assert match_of(f"BIS_DSSCG_{area}").quality == "CLOSE_PROXY"
        assert probe(f"BIS_DSSCG_{area}", client).last == date(2026, 4, 1)
    assert keys[1].endswith("USD._T.N.V.N.C01")  # New Zealand's domestic market


def outage_client(status: int | None, files: BisFileClient, asked: list[str]) -> BisOutageClient:
    """An API that answers `status` to everything, or cannot be reached at all when None."""

    def handler(request: httpx.Request) -> httpx.Response:
        asked.append(request.url.path)
        if status is None:
            raise httpx.ConnectTimeout("no answer")
        return httpx.Response(status, text="Application is not available")

    return BisOutageClient(
        files=files, transport=httpx.MockTransport(handler), sleep=lambda _s: None, max_retries=0
    )


@pytest.mark.parametrize("status", [503, 500, None])
def test_an_outage_turns_to_the_files_for_the_rest_of_the_run(status: int | None) -> None:
    asked: list[str] = []
    with outage_client(status, client_for(HEADER + ROWS), asked) as client:
        for _ in range(2):
            [india] = client.many("WS_X", "Q.IN.LE")
            assert india.observations[-1] == (date(2026, 4, 1), 1397.8)
        assert client.outage
    assert len(asked) == 1  # the API is not asked again


@pytest.mark.parametrize("status", [403, 404, 429])
def test_a_refusal_or_a_wrong_request_never_turns_to_the_files(status: int) -> None:
    files_asked: list[str] = []
    files = client_for(HEADER + ROWS, files_asked)
    with (
        outage_client(status, files, []) as client,
        pytest.raises(SdmxError, match=f"returned {status}"),
    ):
        client.many("WS_X", "Q.IN.LE")
    assert files_asked == [] and client.outage is None


def test_a_file_older_than_the_last_load_changes_nothing(db_session) -> None:  # noqa: F811
    header = (
        "STRUCTURE,STRUCTURE_ID,ACTION,FREQ:Frequency,REF_AREA:Reference area,"
        "TIME_PERIOD:Time period,OBS_VALUE:Observation value,UNIT_MEASURE:Unit\n"
    )
    unit = MEASURES["CBPOL"].unit_measure or "Per cent per year"

    def run(last: float, written: datetime) -> int | None:
        rows = "".join(
            f"dataflow,X,I,M: Monthly,IN: India,{y}-{m:02d},"
            f"{last if (y, m) == (2025, 12) else 5.0},1: {unit}\n"
            for y in range(2020, 2026)
            for m in range(1, 13)
        )
        files = client_for(header + rows)
        with outage_client(503, files, []) as client:
            files._file("WS_CBPOL")
            files.modified["WS_CBPOL"] = written
            [result] = ingest_bis.ingest(
                client, db_session, ["BIS_CBPOL_IN"], today=date(2026, 1, 20), sleep=lambda _s: None
            )
        assert result.error is None
        return result.rows

    def held() -> float | None:
        rows = MacroStore(db_session).session.get(MacroSeriesRow, "BIS_CBPOL_IN")
        assert rows is not None
        return rows.vintage_rows

    now = datetime.now(UTC)
    assert run(5.0, now - timedelta(days=2)) == 72  # nothing stored yet: the file loads
    before = held()
    assert run(5.1, now - timedelta(days=2)) == 0  # written before our last load: left alone
    assert held() == before
    assert run(5.1, now + timedelta(days=1)) == 1  # written since: its revision loads


def test_quoted_labels_and_a_unit_on_a_row_of_its_own_are_read() -> None:
    header = (
        "STRUCTURE,ACTION,FREQ:F,REF_AREA:A,BASKET:B,TIME_PERIOD:T,OBS_VALUE:V,UNIT_MEASURE:U\n"
    )
    rows = (
        'dataflow,I,,"HK: Hong Kong SAR, China","B: Broad, all",,,"882: Index, 2020 = 100"\n'
        'dataflow,I,M: Monthly,"HK: Hong Kong SAR, China","B: Broad, all",2026-10,101.5,\n'
        'dataflow,I,D: Daily,"HK: Hong Kong SAR, China","B: Broad, all",2026-10-01,99,\n'
        'dataflow,I,M: Monthly,"HK: Hong Kong SAR, China",N: Narrow,2026-10,88,\n'
    )
    with client_for(header + rows) as client:
        [series] = client.many("WS_X", "M.HK.B")
    assert series.observations == [(date(2026, 10, 1), 101.5)]
    assert series.attributes["UNIT_MEASURE"] == "Index, 2020 = 100"
