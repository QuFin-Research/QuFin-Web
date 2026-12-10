"""The ONS and BIS release calendars give the real day of each release (rule 9)."""

from datetime import UTC, date, datetime

import httpx

from app.connectors.bis import BisCalendarClient, parse_release_feed
from app.connectors.ons import OnsCalendarClient, parse_release_calendar
from app.data.release_clocks import CLOCKS
from app.jobs import fetch_release_dates
from app.stores.jobs import BlockStore
from app.stores.release_dates import ReleaseDateStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

TODAY = date(2026, 12, 10)


def ics(*events):
    body = "".join(
        f"BEGIN:VEVENT\r\nDTSTART:{start}\r\nSUMMARY:{title}\r\nSTATUS:{status}\r\nEND:VEVENT\r\n"
        for title, start, status in events
    )
    return f"BEGIN:VCALENDAR\r\n{body}END:VCALENDAR\r\n"


ONS_FILE = ics(
    ("Consumer price inflation, UK: November 2026", "20261216T070000Z", "Confirmed"),
    ("Consumer price inflation, UK: November 2026 time series", "20261216T070000Z", "Confirmed"),
    ("Consumer price inflation, UK: December 2026", "20270120T070000Z", "Provisional"),
    ("UK Labour Market: December 2026", "20261215T070000Z", "Confirmed"),
    ("UK trade: October 2026", "20261211T070000Z", "Postponed"),
    ("UK trade: November 2026", "20270115T070000Z", "Confirmed"),
    ("National life tables", "20261210T093000Z", "Confirmed"),
)


def feed(*items):
    body = "".join(
        f"<item><title><![CDATA[{t}]]></title><pubDate>{d}</pubDate></item>" for t, d in items
    )
    return f"<rss><channel>{body}</channel></rss>"


BIS_FILE = feed(
    (
        "Central bank policy rates, 2026-11 / Daily and monthly data",
        "Thu, 03 Dec 2026 10:00:00 GMT",
    ),
    ("Credit to the non-financial sector, 2026-Q2 / Release", "Mon, 07 Dec 2026 10:00:00 GMT"),
    ("Global liquidity, 2026-Q2 / Revision", "Mon, 07 Dec 2026 10:00:00 GMT"),
    ("Global liquidity, 2026-Q3 / Release", "Fri, 29 Jan 2027 10:00:00 GMT"),
    ("Bilateral exchange rates, 2026-10 / Daily and monthly data", "Thu, 19 Nov 2026 10:00:00 GMT"),
)


def ons_client(text):
    return OnsCalendarClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, text=text)),
        sleep=lambda _s: None,
    )


def bis_client(text):
    return BisCalendarClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, text=text)),
        sleep=lambda _s: None,
    )


def test_the_ons_calendar_is_parsed_with_utc_moments_and_status():
    events = parse_release_calendar(ONS_FILE)
    assert len(events) == 7
    assert events[0] == (
        "Consumer price inflation, UK: November 2026",
        datetime(2026, 12, 16, 7, 0, tzinfo=UTC),
        "Confirmed",
    )


def test_only_confirmed_ons_releases_of_ours_are_dated_and_companions_are_left_out(db_session):  # noqa: F811
    store = ReleaseDateStore(db_session)
    result = fetch_release_dates.fetch(db_session, TODAY, ons=ons_client(ONS_FILE))
    assert store.dates("ons", "ONS Consumer price inflation") == [date(2026, 12, 16)]
    assert store.dates("ons", "ONS Labour market overview") == [date(2026, 12, 15)]
    assert store.dates("ons", "ONS UK trade") == [date(2027, 1, 15)]  # October was postponed
    assert ("ons", "ONS Consumer price inflation") in result.stored and not result.failed


def test_the_bis_feed_dates_our_releases_and_leaves_revisions_and_others_out(db_session):  # noqa: F811
    assert len(parse_release_feed(BIS_FILE)) == 5
    store = ReleaseDateStore(db_session)
    fetch_release_dates.fetch(db_session, TODAY, bis=bis_client(BIS_FILE))
    assert store.dates("bis", "BIS Central bank policy rates") == [date(2026, 12, 3)]
    assert store.dates("bis", "BIS Total credit") == [date(2026, 12, 7)]
    assert store.dates("bis", "BIS Global liquidity indicators") == [date(2027, 1, 29)]
    assert not store.dates("bis", "BIS Effective exchange rates")


def test_a_bad_calendar_is_reported_and_a_blocked_supplier_is_not_asked(db_session):  # noqa: F811
    result = fetch_release_dates.fetch(db_session, TODAY, ons=ons_client("nothing here"))
    assert result.failed and not result.stored
    BlockStore(db_session).block("bis", "returned 403", datetime(2026, 12, 1, tzinfo=UTC))
    asked = []
    counting = BisCalendarClient(
        transport=httpx.MockTransport(lambda r: asked.append(r) or httpx.Response(200, text="")),
        sleep=lambda _s: None,
    )
    fetch_release_dates.fetch(db_session, TODAY, bis=counting)
    assert asked == []


def test_each_bis_release_has_its_gmt_clock():
    clock = CLOCKS[("bis", "BIS Central bank policy rates")]
    assert clock.at(date(2026, 12, 3)) == datetime(2026, 12, 3, 10, 0, tzinfo=UTC)
    assert ("ons", "ONS GDP quarterly national accounts") in CLOCKS
