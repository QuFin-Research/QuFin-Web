"""Rule 28: every program shares one count per supplier, and a supplier that failed or refused is
left alone."""

import httpx
import pytest

from app.connectors.base import HttpSource, SourceError
from app.connectors.bls import BlsClient, BlsError
from app.connectors.policy import POLICIES, allowed, policy, supplier
from app.connectors.throttle import FAILS_BEFORE_REST, RestingError, Throttle


class Clock:
    now = 1_000_000.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock()


def gate(tmp_path, clock):
    return Throttle(tmp_path / "gate.db", clock)


def test_two_programs_share_the_gap(tmp_path, clock):
    first, second = gate(tmp_path, clock), gate(tmp_path, clock)
    assert first.book("fred", 2.0, urgent=False) == 0
    assert second.book("fred", 2.0, urgent=False) == 2.0
    assert second.book("ecb", 2.0, urgent=False) == 0  # another supplier is not held up


def test_a_window_is_never_passed_and_releases_keep_their_share(tmp_path, clock):
    throttle = gate(tmp_path, clock)
    bulk = int(40 * (1 - POLICIES["oecd"].reserve))
    for _ in range(bulk):
        throttle.book("oecd", 0, urgent=False)
    with pytest.raises(RestingError, match="budget is spent"):
        throttle.book("oecd", 0, urgent=False)
    assert throttle.book("oecd", 0, urgent=True) == 0
    clock.now += 3601
    assert throttle.book("oecd", 0, urgent=False) == 0


def test_a_supplier_that_keeps_failing_rests_longer_each_time(tmp_path, clock):
    throttle = gate(tmp_path, clock)
    rests = []
    for _ in range(FAILS_BEFORE_REST + 2):
        throttle.failed("abs")
        try:
            throttle.book("abs-gfs", 0, urgent=True)  # the same supplier by another connector
            rests.append(0)
        except RestingError as rest:
            rests.append(rest.until - clock.now)
    assert rests == [0, 0, 0, 0, 300, 600, 1200]
    throttle.succeeded("abs")
    assert throttle.book("abs", 0, urgent=True) == 0


def test_retry_after_is_honoured_and_a_403_waits_for_the_owner(tmp_path, clock):
    throttle = gate(tmp_path, clock)
    throttle.told_to_wait("imf", 900)
    with pytest.raises(RestingError):
        throttle.book("imf", 0, urgent=True)
    clock.now += 901
    assert throttle.book("imf", 0, urgent=True) == 0
    throttle.refuse("imf", "returned 403")
    clock.now += 10 * 86400
    with pytest.raises(RestingError, match="owner"):
        throttle.book("imf", 0, urgent=True)
    assert "imf" in throttle.refusals()
    assert throttle.clear("imf") and throttle.book("imf", 0, urgent=True) == 0


def test_a_connector_that_was_refused_stops_every_other_one(tmp_path, clock):
    class Shop(HttpSource):
        source = "shop"

    calls = []

    def forbidden(request):
        calls.append(1)
        return httpx.Response(403, text="no")

    def client():
        return Shop(
            "https://shop.test",
            transport=httpx.MockTransport(forbidden),
            throttle=gate(tmp_path, clock),
            sleep=lambda _s: None,
        )

    with client() as first, pytest.raises(SourceError, match="returned 403"):
        first.get("/", {})
    with client() as second, pytest.raises(SourceError, match="owner"):
        second.get("/", {})
    assert len(calls) == 1


def test_a_supplier_without_its_own_entry_has_a_ceiling():
    assert policy("somebody_new").windows


def test_a_wait_longer_than_a_run_is_not_retried_and_holds_everyone_off(tmp_path, clock):
    class Shop(HttpSource):
        source = "shop"

    calls = []

    def busy(request):
        calls.append(1)
        return httpx.Response(429, headers={"Retry-After": "3600"}, text="slow down")

    client = Shop(
        "https://shop.test",
        transport=httpx.MockTransport(busy),
        throttle=gate(tmp_path, clock),
        sleep=lambda _s: None,
    )
    with client, pytest.raises(SourceError, match="429"):
        client.get("/", {})
    assert len(calls) == 1
    clock.now += 3599
    with pytest.raises(RestingError):
        gate(tmp_path, clock).book("shop", 0, urgent=True)


def test_bls_saying_its_day_is_spent_stops_every_program(tmp_path, clock):
    def spent(request):
        message = "Request could not be serviced, as the daily threshold has been reached."
        return httpx.Response(200, json={"status": "REQUEST_NOT_PROCESSED", "message": [message]})

    client = BlsClient("key", transport=httpx.MockTransport(spent), throttle=gate(tmp_path, clock))
    with client, pytest.raises(BlsError, match="threshold"):
        client.latest_periods(["X"], 2027)
    with pytest.raises(RestingError):
        gate(tmp_path, clock).book("bls", 0, urgent=True)


def test_limits_are_written_in_words_and_shared_by_connectors_of_one_supplier(tmp_path, clock):
    assert allowed("fred") == "100 a minute, 20,000 a day"
    assert supplier("census_trade") == "census" and supplier("boj_trade") == "boj"
