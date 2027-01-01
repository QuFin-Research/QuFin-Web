"""Shared plumbing for every connector (backlog P1-06).

A connector subclasses `HttpSource` and implements only what is specific to its source: which
endpoints to call and how to parse them. The base gives every source the same behaviour:

- retries with exponential backoff on network errors, 429 and 5xx (honouring `Retry-After`);
- the operating system's certificate store (`truststore`), so TLS-inspecting proxies trusted on
  the machine work;
- a descriptive User-Agent, a minimum gap between requests (`min_interval`, set per source from
  its published limits) and a stop after the supplier refuses (403 or 429): rule 28;
- every response body saved to the raw zone before it is parsed, when one is configured;
- errors that never echo request URLs, so API keys in query strings cannot leak into logs.
"""

import json
import os
import re
import ssl
import time
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any

import httpx
import truststore

from app.connectors.ledger import RequestLedger
from app.connectors.throttle import RestingError, Throttle
from app.stores.raw_zone import RawZone

RETRY_STATUSES = {429, 500, 502, 503, 504}
# The supplier saying no: asking again risks a ban, so the client stops for the rest of the run.
REFUSED_STATUSES = {403, 429}
USER_AGENT = "QuFin-data-client/1.0 (+https://github.com/QuFin-Research/QuFin-Web)"
MAX_RETRY_WAIT = 120.0
# Set by the scheduled refresh: a request made to catch a release is time-critical and may use the
# whole budget, including the share reserved for it (`HttpSource.batch_reserve`).
URGENT_ENV = "QUFIN_URGENT"
# Requests this process sent, by source: how the refresh knows that a supplier was really contacted.
REQUESTS_SENT: Counter[str] = Counter()
# Never written to the request log: a parameter that names a key, and anything in a path shaped
# like one (INEGI puts its token there). Keys sent in headers are not logged at all.
_SECRET_NAME = re.compile(r"key|token|secret|password|userid|appid", re.IGNORECASE)
_SECRET_PART = re.compile(r"[0-9a-f]{8}-[0-9a-f-]{27}|[0-9a-f]{24,}", re.IGNORECASE)


def asked_for(request: httpx.Request) -> str:
    """The request in words fit to keep: method, path, parameters and any series in its body."""
    text = f"{request.method} {_SECRET_PART.sub('***', request.url.path)}"
    params = [(k, v) for k, v in request.url.params.multi_items() if not _SECRET_NAME.search(k)]
    if params:
        text += "?" + "&".join(f"{k}={v}" for k, v in params)
    if request.method == "POST":
        try:
            series = json.loads(request.content)["seriesid"]
        except (ValueError, KeyError, TypeError):
            return text
        text += f" seriesid={','.join(map(str, series))}"
    return text


def asked_wait(retry_after: str | None) -> float | None:
    """The wait a supplier asked for (`Retry-After`: seconds or an HTTP date), if it gave one."""
    if retry_after is None:
        return None
    try:
        wait = float(retry_after)
    except ValueError:
        try:
            when = parsedate_to_datetime(retry_after)
        except (TypeError, ValueError):
            return None
        if when.tzinfo is None:
            when = when.replace(tzinfo=UTC)
        wait = (when - datetime.now(UTC)).total_seconds()
    return max(wait, 0.0)


def retry_delay(retry_after: str | None, attempt: int) -> float:
    """Seconds to wait before a retry: what the supplier asked, else backoff."""
    wait = asked_wait(retry_after)
    return float(2**attempt) if wait is None else min(wait, MAX_RETRY_WAIT)


def may_retry(res: httpx.Response, attempt: int, retries: int) -> bool:
    """A passing failure is tried again, but never sooner than the supplier asked: a longer wait
    than one run can sit out ends the run, and the shared gate keeps everyone else off too."""
    if res.status_code not in RETRY_STATUSES or attempt >= retries:
        return False
    return (asked_wait(res.headers.get("retry-after")) or 0.0) <= MAX_RETRY_WAIT


class SourceError(Exception):
    pass


class HttpSource:
    source = "source"  # raw-zone folder and error prefix; set by each connector
    min_interval = 0.0  # seconds between requests, set per connector from its supplier's limits
    # (requests, seconds): the most requests allowed in any window, for a supplier that caps them
    # per hour. The data is then taken in batches: once the budget is spent the connector stops
    # with a deferred error and a later run takes the rest (rule 28).
    batch: tuple[int, float] | None = None
    # Part of that budget kept back for time-critical requests (a release being polled for), so a
    # bulk load can never use up the requests a release needs. Bulk work gets `size - reserve`.
    batch_reserve = 0
    error: type[SourceError] = SourceError

    def __init__(
        self,
        base_url: str = "",
        *,
        transport: httpx.BaseTransport | None = None,
        max_retries: int = 3,
        sleep: Callable[[float], None] = time.sleep,
        raw: RawZone | None = None,
        timeout: float = 30.0,
        headers: dict[str, str] | None = None,
        min_interval: float | None = None,
        ledger: RequestLedger | None = None,
        throttle: Throttle | None = None,
        urgent: bool = False,
    ) -> None:
        self._client = httpx.Client(
            base_url=base_url.rstrip("/"),
            timeout=timeout,
            transport=transport,
            headers={"User-Agent": USER_AGENT, **(headers or {})},
            verify=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT),
            event_hooks={"request": [self._sent], "response": [self._heard]},
        )
        self._max_retries = max_retries
        self._sleep = sleep
        self._raw = raw
        self._min_interval = self.min_interval if min_interval is None else min_interval
        self._last_request: float | None = None
        self._refused = False
        self._ledger = ledger
        self._urgent = urgent or bool(os.environ.get(URGENT_ENV))
        # A transport is given only to stand in for the supplier: nothing real to pace then.
        self._throttle = throttle or (Throttle() if transport is None else None)

    def _sent(self, request: httpx.Request) -> None:
        if self._throttle is not None:
            what = asked_for(request)
            request.extensions["logged"] = self._throttle.sent(self.source, what)

    def _heard(self, response: httpx.Response) -> None:
        row = response.request.extensions.get("logged")
        if self._throttle is not None and row:
            self._throttle.answered(row, response.status_code)

    @property
    def refused(self) -> bool:
        """The supplier refused a request, so this run asks it nothing more."""
        return self._refused

    @property
    def has_ledger(self) -> bool:
        return self._ledger is not None

    def close(self) -> None:
        self._client.close()

    def __enter__(self):
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def describe_error(self, res: httpx.Response) -> str:
        """The source's own explanation of a failed request, without the URL."""
        return res.text[:200] or res.reason_phrase

    def _before_request(self) -> None:
        """Keep the minimum gap between requests; never ask again once the supplier has refused."""
        if self._refused:
            raise self.error(f"{self.source} refused an earlier request; not asking again this run")
        if self.batch is not None and self._ledger is not None:
            size, window = self.batch
            allowed = size if self._urgent else size - self.batch_reserve
            if self._ledger.used(self.source, window) >= allowed:
                resume = datetime.fromtimestamp(
                    self._ledger.resume_at(self.source, allowed, window), UTC
                )
                exc = self.error(
                    f"{self.source} request budget ({allowed} per {int(window // 60)} minutes) "
                    f"is spent; the rest waits for a later run, after {resume:%H:%M} UTC"
                )
                exc.deferred = True  # type: ignore[attr-defined]
                raise exc
            self._ledger.record(self.source, window)
        if self._throttle is not None:
            try:
                queued = self._throttle.book(self.source, self._min_interval, self._urgent)
            except RestingError as rest:
                exc = self.error(f"{rest}; it waits for a later run")
                exc.deferred = True  # type: ignore[attr-defined]
                raise exc from None
            if queued > 0:
                self._sleep(queued)
        if self._min_interval and self._last_request is not None:
            wait = self._min_interval - (time.monotonic() - self._last_request)
            if wait > 0:
                self._sleep(wait)
        self._last_request = time.monotonic()
        REQUESTS_SENT[self.source] += 1

    def _used_up(self, seconds: float) -> None:
        """The supplier says its allowance is spent: nobody asks again for `seconds`."""
        self._refused = True
        if self._throttle is not None:
            self._throttle.told_to_wait(self.source, seconds)

    def _unreachable(self) -> None:
        if self._throttle is not None:
            self._throttle.failed(self.source)

    def _answered(self) -> None:
        if self._throttle is not None:
            self._throttle.succeeded(self.source)

    def _fail(self, res: httpx.Response) -> SourceError:
        if res.status_code in REFUSED_STATUSES:
            self._refused = True
        if self._throttle is not None:
            if res.status_code == 403:
                self._throttle.refuse(self.source, "returned 403")
            elif res.status_code == 429:
                self._throttle.told_to_wait(self.source, asked_wait(res.headers.get("retry-after")))
            elif res.status_code in RETRY_STATUSES:
                self._throttle.failed(self.source)
        return self.error(f"{self.source} returned {res.status_code}: {self.describe_error(res)}")

    def post_json(self, path: str, payload: dict[str, Any], raw_name: str | None = None) -> dict:
        """POST a JSON body, for the sources that take their query that way.

        Same retry policy as the base class's GET: network errors, 429 and 5xx are
        retried with backoff.
        """
        content = json.dumps(payload).encode()
        for attempt in range(self._max_retries + 1):
            self._before_request()
            try:
                res = self._client.post(path, content=content)
            except httpx.HTTPError as exc:
                if attempt == self._max_retries:
                    self._unreachable()
                    raise self.error(
                        f"{self.source} request failed: {type(exc).__name__}"
                    ) from None
                self._sleep(2**attempt)
                continue
            if may_retry(res, attempt, self._max_retries):
                self._sleep(retry_delay(res.headers.get("retry-after"), attempt))
                continue
            if res.status_code != 200:
                raise self._fail(res)
            self._answered()
            if self._raw is not None and raw_name:
                self._raw.save(self.source, raw_name, res.content)
            try:
                return json.loads(res.content.decode("utf-8-sig"))
            except ValueError:
                raise self.error(f"{self.source} returned a response that is not JSON") from None
        raise self.error(f"{self.source} kept failing")  # pragma: no cover

    def get(
        self,
        path: str,
        params: dict[str, Any],
        raw_name: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        for attempt in range(self._max_retries + 1):
            self._before_request()
            try:
                res = self._client.get(path, params=params, headers=headers)
            except httpx.HTTPError as exc:
                if attempt == self._max_retries:
                    self._unreachable()
                    raise self.error(
                        f"{self.source} request failed: {type(exc).__name__}"
                    ) from None
                self._sleep(2**attempt)
                continue
            if may_retry(res, attempt, self._max_retries):
                self._sleep(retry_delay(res.headers.get("retry-after"), attempt))
                continue
            if res.status_code != (206 if headers and "Range" in headers else 200):
                raise self._fail(res)
            self._answered()
            if self._raw is not None and raw_name:
                self._raw.save(self.source, raw_name, res.content)
            return res
        raise self.error(f"{self.source} kept failing")  # pragma: no cover

    def get_json(self, path: str, params: dict[str, Any], raw_name: str | None = None) -> Any:
        res = self.get(path, params, raw_name)
        try:
            # utf-8-sig: some sources (the IMF) start their JSON with a byte-order mark.
            return json.loads(res.content.decode("utf-8-sig"))
        except ValueError:
            raise self.error(f"{self.source} returned a response that is not JSON") from None
