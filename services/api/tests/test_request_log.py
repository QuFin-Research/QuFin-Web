"""Every request is recorded with what it asked for, so repeats and retries can be counted
(rule 28). No key or token is ever written."""

import httpx
import pytest

from app import cli
from app.connectors.base import HttpSource, SourceError
from app.connectors.throttle import Throttle


def source(tmp_path, status=200, **kwargs):
    throttle = Throttle(tmp_path / "requests.db")
    transport = httpx.MockTransport(lambda _request: httpx.Response(status, json={}))
    client = HttpSource(
        "https://example.test", transport=transport, throttle=throttle, max_retries=0, **kwargs
    )
    return throttle, client


def test_a_request_is_recorded_with_what_it_asked_and_the_answer(tmp_path):
    throttle, client = source(tmp_path)
    client.get("/series", {"series_id": "UNRATE"})
    [row] = throttle.log()
    assert (row.source, row.status) == ("source", 200)
    assert row.what == "GET /series?series_id=UNRATE"
    assert row.command and row.took is not None


def test_a_refused_request_is_recorded_too(tmp_path):
    throttle, client = source(tmp_path, status=404)
    with pytest.raises(SourceError):
        client.get("/x", {})
    assert [row[3] for row in throttle.log()] == [404]


@pytest.mark.parametrize("name", ["api_key", "key", "UserID", "appId", "registrationkey"])
def test_a_key_in_the_query_is_never_written(tmp_path, name):
    throttle, client = source(tmp_path)
    client.get("/data", {name: "s3cret-value", "geo": "FR"})
    assert throttle.log()[0][2] == "GET /data?geo=FR"


def test_a_token_in_the_path_is_never_written(tmp_path):
    throttle, client = source(tmp_path)
    client.get("/INDICATOR/123/2.0/0a1b2c3d-0a1b-2c3d-4e5f-0a1b2c3d4e5f", {})
    client.get("/INDICATOR/123/2.0/0123456789abcdef0123456789abcdef", {})
    assert [row[2] for row in throttle.log()] == ["GET /INDICATOR/123/2.0/***"] * 2


def test_the_series_asked_in_a_request_body_are_recorded_without_the_key(tmp_path):
    throttle, client = source(tmp_path)
    client._client.post("/timeseries", json={"seriesid": ["A", "B"], "registrationkey": "s3cret"})
    assert throttle.log()[0][2] == "POST /timeseries seriesid=A,B"


def test_the_command_counts_what_was_asked_again(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("QUFIN_THROTTLE_FILE", str(tmp_path / "requests.db"))
    _throttle, client = source(tmp_path)
    for series in ("A", "A", "B"):
        client.get("/series", {"series_id": series})
    cli.main(["request-log", "--repeats", "5"])
    out = capsys.readouterr().out.splitlines()
    assert out[1].split()[-3:] == ["3", "2", "0"]
    assert out[2] == "   2 x source GET /series?series_id=A"
