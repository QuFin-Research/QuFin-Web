"""Treasury Fiscal Data: release dates, connector and ingest."""

from datetime import date

import httpx
import pytest

from app.connectors.treasury import TreasuryClient, TreasuryError
from app.data.treasury_calendar import debt_to_penny_release, monthly_release
from app.jobs import ingest_treasury
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)


@pytest.mark.parametrize(
    ("record", "released"),
    [
        (date(2026, 11, 4), date(2026, 11, 5)),  # Wednesday -> Thursday
        (date(2026, 11, 6), date(2026, 11, 9)),  # Friday -> Monday
        (date(2026, 11, 10), date(2026, 11, 12)),  # Veterans Day skipped (as on the calendar)
    ],
)
def test_debt_to_penny_is_published_the_next_business_day(record, released):
    assert debt_to_penny_release(record) == released


@pytest.mark.parametrize(
    ("month", "released"),
    [
        (date(2026, 10, 1), date(2026, 11, 5)),  # Fiscal Data calendar, checked 5 Nov 2026
        (date(2026, 11, 1), date(2026, 12, 4)),
        (date(2026, 12, 1), date(2027, 1, 7)),  # New Year's Day is not a business day
    ],
)
def test_monthly_datasets_are_published_on_the_fourth_business_day(month, released):
    assert monthly_release(month) == released


def _client(routes):
    def handler(request: httpx.Request):
        path = request.url.path.rsplit("/", 1)[-1]
        rows = routes[path]
        size = int(request.url.params["page[size]"])
        page = int(request.url.params["page[number]"])
        pages = max(1, -(-len(rows) // size))
        assert request.url.params["filter"].startswith("record_date:gte:")
        return httpx.Response(
            200,
            json={"data": rows[(page - 1) * size : page * size], "meta": {"total-pages": pages}},
        )

    return TreasuryClient(transport=httpx.MockTransport(handler), sleep=lambda _s: None)


EXPENSE = [
    {"record_date": "2026-09-30", "month_expense_amt": "60.5"},
    {"record_date": "2026-09-30", "month_expense_amt": "-0.5"},  # amortised premium
    {"record_date": "2026-10-31", "month_expense_amt": "100"},
    {"record_date": "2026-10-31", "month_expense_amt": "4.4"},
]


def test_interest_expense_sums_every_line_per_month(monkeypatch):
    from app.connectors import treasury

    monkeypatch.setattr(treasury, "PAGE_SIZE", 3)  # forces a second page
    client = _client({"interest_expense": EXPENSE})
    assert client.interest_expense(date(2026, 1, 1)) == [
        (date(2026, 9, 1), 60.0),
        (date(2026, 10, 1), 104.4),
    ]


def test_missing_rate_class_fails_instead_of_loading_nothing():
    client = _client({"avg_interest_rates": []})
    with pytest.raises(TreasuryError):
        client.average_interest_rate("Total Marketable", date(2026, 1, 1))
    with pytest.raises(TreasuryError):
        client.average_interest_rate("Total,record_date:lt:2000", date(2026, 1, 1))


def test_ingest_dates_records_by_their_release(db_session):  # noqa: F811
    client = _client(
        {
            "debt_to_penny": [
                {"record_date": "2026-11-03", "tot_pub_debt_out_amt": "40547403570984.82"},
                {"record_date": "2026-11-04", "tot_pub_debt_out_amt": "40550000000000.00"},
            ],
            "avg_interest_rates": [{"record_date": "2026-10-31", "avg_interest_rate_amt": "3.570"}],
            "interest_expense": EXPENSE,
        }
    )
    fiscal = [s for s in ingest_treasury.SERIES if s != "TREAS_RESERVES_XGOLD"]
    results = ingest_treasury.ingest(
        client, db_session, [*fiscal, "UNRATE"], today=date(2026, 11, 6)
    )
    assert [r.rows for r in results[:3]] == [2, 1, 2]
    assert results[3].error == "not a Treasury series in the catalog"
    store = MacroStore(db_session)
    # The 4 November figure was public on 5 November, not before.
    assert [v.value for v in store.as_of("TREAS_DEBT_TOTAL", date(2026, 11, 4))] == [
        40547403570984.82
    ]
    assert store.as_of("TREAS_AVG_RATE_MARKETABLE", date(2026, 11, 4)) == []
    assert store.get_series("TREAS_INTEREST_EXPENSE").source_name.startswith("U.S. Department")


def test_client_keeps_paging_when_the_page_count_is_missing(monkeypatch):
    """No `total-pages` metadata: a full page means more may follow, never a silent stop."""
    from app.connectors import treasury

    rows = [
        {"record_date": f"2026-09-{d:02d}", "tot_pub_debt_out_amt": str(d)} for d in range(1, 8)
    ]

    def handler(request: httpx.Request):
        size = int(request.url.params["page[size]"])
        page = int(request.url.params["page[number]"])
        return httpx.Response(200, json={"data": rows[(page - 1) * size : page * size]})

    monkeypatch.setattr(treasury, "PAGE_SIZE", 3)
    client = TreasuryClient(transport=httpx.MockTransport(handler), sleep=lambda _s: None)
    assert len(client.total_public_debt(date(2026, 9, 1))) == 7


# --- the weekly reserve position (HTML pages, no API) ---------------------------------------------


def _page(total: str, gold: str = "11,041", week: str = "December 4, 2026") -> str:
    return (
        "<h3>I. Official reserve assets and other foreign currency assets (in US millions)</h3>"
        f"<p>{week}</p><table><tbody><tr><th>A. Official reserve assets "
        "(in US millions unless otherwise specified) <sup>1</sup></th>"
        f"<td colspan=3>{total}</td></tr>"
        "<tr><th>&nbsp; (2) IMF reserve position<sup> 2</sup></th><td>&nbsp;</td><td>&nbsp;</td>"
        "<td>30,253</td></tr>"
        f"<tr><th>&nbsp; (4) gold (including gold deposits)<sup>3</sup></th><td>&nbsp;</td>"
        f"<td>&nbsp;</td><td>{gold}</td></tr>"
        "<tr><th>--volume in millions of fine troy ounces</th><td>&nbsp;</td><td>&nbsp;</td>"
        "<td>261.499</td></tr></tbody></table>"
    )


def _reserves_client(pages: dict[str, str]):
    index = "".join(f'<a href="/data/us-international-reserve-position/{d}">x</a>' for d in pages)

    def handler(request: httpx.Request):
        path = request.url.path
        if path.endswith("us-international-reserve-position"):
            return httpx.Response(200, text=index)
        return httpx.Response(200, text=pages[path.rsplit("/", 1)[-1]])

    return TreasuryClient(transport=httpx.MockTransport(handler), sleep=lambda _s: None)


def test_reserves_exclude_gold_and_start_at_the_week_asked_for():
    client = _reserves_client(
        {
            "11272026": _page("$248,307", week="November 27, 2026"),
            "12042026": _page("$246,764"),
            "04062012": _page("148,518", week="April 6, 2012"),
        }
    )
    assert client.reserves_excluding_gold(date(2026, 1, 1)) == [
        (date(2026, 11, 27), 237266.0),
        (date(2026, 12, 4), 235723.0),
    ]
    assert client.reserves_excluding_gold(date(2012, 1, 1))[0] == (date(2012, 4, 6), 137477.0)


def test_a_reserve_page_without_gold_stops_the_load_instead_of_storing_a_hole():
    page = _page("$1").replace("<td>11,041</td>", "<td>&nbsp;</td>")
    client = _reserves_client({"12042026": page})
    with pytest.raises(TreasuryError, match="no total or no gold"):
        client.reserves_excluding_gold(date(2026, 1, 1))


def test_a_page_stating_another_week_is_refused():
    client = _reserves_client({"12042026": _page("$1", week="December 11, 2026")})
    with pytest.raises(TreasuryError, match="another week"):
        client.reserves_excluding_gold(date(2026, 1, 1))


def test_the_dead_index_link_of_17_july_2019_is_read_from_the_page_of_the_19th():
    pages = {"07172019": "", "07192019": _page("11,141", week="July 19, 2019")}
    index = '<a href="/data/us-international-reserve-position/07172019">x</a>'

    def handler(request: httpx.Request):
        name = request.url.path.rsplit("/", 1)[-1]
        if name == "us-international-reserve-position":
            return httpx.Response(200, text=index)
        return httpx.Response(200, text=pages[name]) if pages[name] else httpx.Response(404)

    client = TreasuryClient(transport=httpx.MockTransport(handler), sleep=lambda _s: None)
    assert client.reserves_excluding_gold(date(2019, 1, 1)) == [(date(2019, 7, 19), 100.0)]


def test_reserves_are_posted_the_wednesday_after_the_week():
    from app.data.treasury_calendar import reserves_release

    assert reserves_release(date(2026, 12, 4)) == date(2026, 12, 9)  # page modified 9 Dec
    assert reserves_release(date(2026, 11, 27)) == date(2026, 12, 2)  # modified 2 Dec
    assert reserves_release(date(2026, 12, 18)) == date(2026, 12, 23)


def test_reserves_resume_from_the_recent_weeks_once_stored(db_session):  # noqa: F811
    asked = []
    pages = {
        "11202026": _page("$240,000", week="November 20, 2026"),
        "11272026": _page("$248,307", week="November 27, 2026"),
    }
    client = _reserves_client(pages)
    real = client.reserves_excluding_gold
    client.reserves_excluding_gold = lambda start: asked.append(start) or real(start)  # type: ignore[method-assign]
    ingest_treasury.ingest(
        client, db_session, ["TREAS_RESERVES_XGOLD"], date(2012, 1, 1), date(2026, 12, 1)
    )
    ingest_treasury.ingest(
        client, db_session, ["TREAS_RESERVES_XGOLD"], date(2012, 1, 1), date(2026, 12, 3)
    )
    assert asked == [date(2012, 1, 1), date(2026, 10, 30)]  # 28 days before 27 Nov


@pytest.mark.parametrize(
    ("link", "stated", "week"),
    [
        (date(2026, 12, 4), date(2026, 12, 4), date(2026, 12, 4)),
        (date(2016, 1, 8), date(2015, 1, 8), date(2016, 1, 8)),  # wrong year in the page
        (date(2014, 1, 10), date(2014, 1, 7), date(2014, 1, 10)),  # a Tuesday: the link is right
        (date(2020, 5, 5), date(2020, 5, 1), date(2020, 5, 1)),  # link a Tuesday, page a Friday
        (date(2022, 4, 1), None, date(2022, 4, 1)),  # no date in the page
    ],
)
def test_the_week_is_the_friday_when_a_link_and_its_page_disagree(link, stated, week):
    from app.connectors.treasury import _week_of

    assert _week_of(link, stated, "x") == week


def test_two_different_fridays_are_refused_and_a_split_amount_is_read():
    from app.connectors.treasury import _amount, _week_of

    with pytest.raises(TreasuryError):
        _week_of(date(2026, 12, 4), date(2026, 12, 11), "x")
    assert _amount(["A. Official reserve assets", "$242, 305"]) == 242305.0
