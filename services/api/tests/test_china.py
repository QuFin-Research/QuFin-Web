"""China: GDP growth from the OECD, output and retail sales from the statistics office's pages."""

# ruff: noqa: F811

from datetime import date

import httpx
import pytest

from app.connectors.nbs import NbsClient, NbsError, parse_list, parse_release, period_of
from app.data.gap_ids import CHINA_FLOWS
from app.data.indicator_concepts import SERIES_CONCEPTS
from app.data.licences import licence_reason
from app.data.macro_catalog import BY_ID
from app.data.nbs_ids import NBS_RELEASES, NBS_SERIES
from app.data.series_units import SERIES_UNITS
from app.domain.units import classify
from app.jobs import ingest_nbs
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)


def page(title, row, stamp="2026-12-16 10:00"):
    cells = "".join(f"<td><p>{c}</p></td>" for c in row)
    return (
        f"<html><head><title> {title} </title></head><body>{stamp} Print"
        f"<table><tr><td>Indicator</td><td>x</td><td>y</td></tr><tr>{cells}</tr></table></body>"
    )


OUTPUT = ["Value Added of Industrial Enterprises Above the Designated Size", "…", "4.6", "…", "5.2"]
RETAIL = ["Total retail sales of consumer goods", "44096", "0.5", "460560", "1.0"]
RETAIL_TITLE = "Total Retail Sales of Consumer Goods from January to November 2026"


def test_the_growth_rate_is_used_as_published_and_never_changed_again():
    (gdp,) = CHINA_FLOWS
    assert gdp.published_as_change and BY_ID[gdp.id].published_as_change
    assert SERIES_UNITS[gdp.id] == ("rate_percent", None)
    assert BY_ID["NBS_INDUSTRIAL_OUTPUT_YOY"].published_as_change
    assert not BY_ID["NBS_RETAIL_SALES"].published_as_change


def test_both_series_have_a_concept_a_unit_and_the_licence_tag():
    for s in NBS_SERIES:
        assert SERIES_CONCEPTS[("CN", s.id)] == s.concept and s.id in SERIES_UNITS
        unit = classify(s.units, "CN", "nbs")
        assert (unit.kind, unit.currency) == (s.unit_kind, s.currency)
        assert licence_reason(s.id, None, ingest_nbs.NBS_PUBLISHER)


def test_a_title_names_the_last_month_it_covers():
    assert period_of(RETAIL_TITLE) == (date(2026, 11, 1), False)
    assert period_of("Industrial Production Operation from January to February 2026") == (
        date(2026, 2, 1),
        True,
    )
    assert period_of("Total Retail Sales of Consumer Goods in the First Half of 2026") == (
        date(2026, 6, 1),
        False,
    )
    assert period_of("Total Retail Sales of Consumer Goods in December") is None


def test_the_headline_row_gives_growth_for_output_and_the_amount_for_retail_sales():
    period = date(2026, 11, 1)
    output = parse_release(
        page("Industrial Production Operation in November 2026", OUTPUT), "industry", period
    )
    assert (output.value, output.published) == (4.6, date(2026, 12, 16))
    old = ["Value-added of Industry Above Designated Size", "…", "35.1"]
    title = "Industrial Production Operation from January to February 2021"
    assert parse_release(page(title, old), "industry", date(2021, 2, 1)).value == 35.1
    assert parse_release(page(RETAIL_TITLE, RETAIL), "retail", period).value == 44096


@pytest.mark.parametrize(
    ("html", "message"),
    [
        (page("Total Retail Sales of Consumer Goods in October 2026", RETAIL), "is titled"),
        (page(RETAIL_TITLE, ["Urban", "1", "2"]), "no headline row"),
        (page(RETAIL_TITLE, [RETAIL[0], "…", "0.5"]), "not a number"),
        (page(RETAIL_TITLE, RETAIL, stamp=""), "no publication time"),
    ],
)
def test_a_page_that_is_not_as_expected_is_refused(html, message):
    with pytest.raises(NbsError, match=message):
        parse_release(html, "retail", date(2026, 11, 1))


def test_january_and_february_are_split_for_sales_and_kept_in_february_for_output():
    two = ingest_nbs.Release(date(2026, 2, 1), date(2026, 3, 17), 86079.0, True)
    assert ingest_nbs.observations("retail", [two]) == [
        (date(2026, 1, 1), 4303950.0),
        (date(2026, 2, 1), 4303950.0),
    ]
    assert ingest_nbs.observations("industry", [two]) == [(date(2026, 2, 1), 86079.0)]


def site(calls):
    """The list holds a December release the project has not seen, and November's."""
    listing = (
        '<a href="./202701/t20270119_1.html">1.Total Retail Sales of Consumer Goods in December '
        '2026</a><a href="./202612/t20261217_1966110.html">5.' + RETAIL_TITLE + "</a>"
    )

    def answer(request):
        name = request.url.path.removeprefix("/english/PressRelease/")
        calls.append(name)
        if name == "":
            return httpx.Response(200, text=listing)
        if name == "202701/t20270119_1.html":
            row = [RETAIL[0], "45500", "0.8", "506060", "1.0"]
            title = "Total Retail Sales of Consumer Goods in December 2026"
            return httpx.Response(200, text=page(title, row, "2027-01-19 10:00"))
        return httpx.Response(200, text=page(RETAIL_TITLE, RETAIL))

    return NbsClient(transport=httpx.MockTransport(answer), sleep=lambda _s: None)


def test_the_list_gives_new_releases_and_its_oldest_day():
    listing = '<a href="./202612/t20261217_1966110.html">5.' + RETAIL_TITLE + "</a>"
    found = {date(2026, 11, 1): "202612/t20261217_1966110"}
    assert parse_list(listing, "retail") == (found, date(2026, 12, 17))
    assert parse_list(listing, "industry") == ({}, date(2026, 12, 17))


def test_a_refresh_reads_only_the_newest_releases():
    calls = []
    releases = site(calls).releases("retail", date(2026, 11, 1), NBS_RELEASES["retail"])
    assert [(r.period, r.value) for r in releases] == [
        (date(2026, 11, 1), 44096.0),
        (date(2026, 12, 1), 45500.0),
    ]
    assert len(calls) == 3


def test_a_load_dates_each_month_by_its_release_and_joins_the_older_copy(db_session, monkeypatch):
    monkeypatch.setitem(ingest_nbs.NBS_RELEASES, "retail", {"2026-11": "202612/t20261217_1966110"})
    monkeypatch.setattr(ingest_nbs, "DEFAULT_OBSERVATION_START", date(2026, 11, 1))
    seen = {}
    store = MacroStore.record_latest

    def spy(self, meta, observations, release_of, today, **kw):
        seen["values"] = list(observations)
        seen["dates"] = [release_of(p) for p, _ in seen["values"]]
        return store(self, meta, seen["values"], release_of, today, lifecycle="staged")

    monkeypatch.setattr(MacroStore, "record_latest", spy)
    (result,) = ingest_nbs.ingest(
        site([]),
        db_session,
        ["NBS_RETAIL_SALES"],
        today=date(2027, 1, 20),
        older=lambda _s, _d: [(date(2026, 10, 1), 1.0), (date(2026, 11, 1), 2.0)],
    )
    assert result.error is None
    assert seen["values"] == [
        (date(2026, 10, 1), 1.0),
        (date(2026, 11, 1), 4409600.0),
        (date(2026, 12, 1), 4550000.0),
    ]
    assert seen["dates"] == [date(2026, 11, 18), date(2026, 12, 16), date(2027, 1, 19)]
