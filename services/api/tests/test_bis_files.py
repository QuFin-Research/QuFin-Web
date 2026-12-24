"""The BIS's download files answer like its API."""

import io
import zipfile
from datetime import date

import httpx
import pytest

from app.connectors.bis_files import BisFileClient
from app.connectors.sdmx import SdmxError
from app.data.bis_ids import MEASURES
from app.data.indicator_concepts import SERIES_CONCEPTS
from app.data.match_quality import match_of
from app.jobs.probe import probe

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
