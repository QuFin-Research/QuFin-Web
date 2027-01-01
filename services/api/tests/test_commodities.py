"""Commodity fundamentals and prices: release rules, no forecasts stored, units, licences."""

# Fixtures imported from test_macro_api are used by name, which ruff reads as redefinition.
# ruff: noqa: F811

import io
import zipfile
from datetime import UTC, date, datetime

import httpx
import pytest

from app.connectors.eia import EiaClient, EiaError
from app.connectors.pinksheet import PinkSheetClient, PinkSheetError, parse_workbook
from app.data.commodity_calendar import gas_storage_release, pink_sheet_release, steo_release
from app.data.commodity_ids import ENERGY_BY_ID, ENERGY_SERIES, PINK_SHEET, PRICE_SERIES
from app.data.credits import credit_for
from app.data.licences import licence_reason
from app.data.macro_catalog import BY_ID
from app.data.release_times import release_day, release_time
from app.domain.units import classify
from app.jobs.coverage_matrix import concept_scopes
from app.jobs.ingest_eia import energy_observations
from app.jobs.ingest_worldbank import ingest_prices, monthly_prices
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

TODAY = date(2026, 12, 26)
# https://www.eia.gov/outlooks/steo/release_schedule.php, read 26 Dec 2026.
STEO_2027 = [
    (1, 12), (2, 9), (3, 9), (4, 6), (5, 11), (6, 8), (7, 7), (8, 10), (9, 8), (10, 13), (11, 9),
    (12, 7),
]  # fmt: skip


def test_the_outlook_rule_gives_every_date_the_eia_lists_for_2027():
    periods = [date(2026, 12, 1), *(date(2027, m, 1) for m in range(1, 12))]
    assert [steo_release(p) for p in periods] == [date(2027, m, d) for m, d in STEO_2027]


def test_gas_storage_is_thursday_except_on_the_days_the_eia_lists():
    assert gas_storage_release(date(2026, 12, 11)) == date(2026, 12, 17)
    assert gas_storage_release(date(2026, 12, 18)) == date(2026, 12, 23)  # Christmas week
    assert gas_storage_release(date(2024, 11, 22)) == date(2024, 11, 29)  # not listed: later
    noon = release_time("EIA_GAS_STORAGE", "eia", date(2026, 12, 23))
    assert noon is not None and noon.at.hour == 17  # noon in New York
    hour = release_time("EIA_GAS_STORAGE", "eia", date(2026, 12, 17))
    assert hour is not None and hour.at.hour == 15 and hour.at.minute == 30  # 10:30 in New York
    outlook = release_time("EIA_WORLD_OIL_SUPPLY", "eia", date(2026, 12, 8))
    assert outlook.at == datetime(2026, 12, 8, 17, 0, tzinfo=UTC)  # noon in New York


def test_prices_are_dated_on_the_third_working_day_of_the_next_month():
    assert pink_sheet_release(date(2026, 11, 1)) == date(2026, 12, 3)
    assert pink_sheet_release(date(2026, 12, 1)) == date(2027, 1, 6)
    assert release_day("WB_PRICE_GOLD", "worldbank", date(2026, 11, 1)) == date(2026, 12, 3)
    assert release_day("WB_GDP_ALB", "worldbank", date(2024, 1, 1)) is None


def eia(rows):
    def handler(request):
        assert request.url.path.startswith("/v2/seriesid/")
        return httpx.Response(200, json={"response": {"total": len(rows), "data": rows}})

    return EiaClient("key", transport=httpx.MockTransport(handler), sleep=lambda _s: None)


def outlook(period, value, unit="million barrels per day"):
    return {"period": period, "value": value, "unit": unit, "seriesDescription": "World"}


def test_a_forecast_month_is_never_stored():
    rows = [outlook(p, 100.0) for p in ("2027-12", "2027-01", "2026-12", "2026-11", "2026-10")]
    spec = ENERGY_BY_ID["EIA_WORLD_OIL_DEMAND"]
    got = energy_observations(eia(rows), spec, None, TODAY)
    assert [p for p, _ in got] == [date(2026, 10, 1), date(2026, 11, 1)]
    # The day before December's outlook, November was still a forecast.
    before = energy_observations(eia(rows), spec, None, date(2026, 12, 7))
    assert [p for p, _ in before] == [date(2026, 10, 1)]


def test_a_changed_unit_stops_the_series():
    with pytest.raises(EiaError, match="expected"):
        energy_observations(
            eia([outlook("2026-10", 1.0, "barrels")]), ENERGY_BY_ID["EIA_WORLD_OIL_DEMAND"], None,
            TODAY,
        )  # fmt: skip


def workbook(rows):
    """A one-sheet .xlsx with inline numbers and shared strings, as the reader expects."""
    texts: list[str] = []

    def cell(ref, value):
        if isinstance(value, str):
            texts.append(value)
            return f'<c r="{ref}" t="s"><v>{len(texts) - 1}</v></c>'
        return f'<c r="{ref}"><v>{value}</v></c>'

    body = "".join(
        f'<row r="{i}">'
        + "".join(cell(f"{'ABCDEFG'[j]}{i}", v) for j, v in enumerate(r) if v is not None)
        + "</row>"
        for i, r in enumerate(rows, 1)
    )
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    pack = "http://schemas.openxmlformats.org/package/2006/relationships"
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as book:
        book.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets>'
            '<sheet name="Monthly Prices" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        book.writestr(
            "xl/_rels/workbook.xml.rels",
            f'<Relationships xmlns="{pack}"><Relationship Id="rId1" '
            'Target="worksheets/sheet1.xml"/></Relationships>',
        )
        book.writestr(
            "xl/sharedStrings.xml",
            f'<sst xmlns="{main}">' + "".join(f"<si><t>{t}</t></si>" for t in texts) + "</sst>",
        )
        book.writestr(
            "xl/worksheets/sheet1.xml",
            f'<worksheet xmlns="{main}"><sheetData>{body}</sheetData></worksheet>',
        )
    return out.getvalue()


ROWS = [
    ["World Bank Commodity Price Data (The Pink Sheet)"],
    [None, "Gold", "Iron ore, cfr spot", "Beef **"],
    [None, "($/troy oz)", "($/dmtu)", "($/kg)"],
    ["2005M12", 510.1, 65, 2.5],
    ["2006M01", 549.9, 67.2, ".."],
]
FILE = (
    "https://thedocs.worldbank.org/en/doc/abc-0050012026/related/CMO-Historical-Data-Monthly.xlsx"
)


def sheet_client(rows=ROWS, page=f'<a href="{FILE}">Monthly prices</a>'):
    def handler(request):
        if request.url.host == "thedocs.worldbank.org":
            return httpx.Response(200, content=workbook(rows))
        return httpx.Response(200, text=page)

    return PinkSheetClient(transport=httpx.MockTransport(handler), sleep=lambda _s: None)


def test_the_workbook_is_read_by_heading_and_missing_prices_are_skipped():
    found = parse_workbook(workbook(ROWS))
    assert found["Gold"] == ("$/troy oz", [(date(2005, 12, 1), 510.1), (date(2006, 1, 1), 549.9)])
    assert found["Beef"][1] == [(date(2005, 12, 1), 2.5)]


def test_iron_ore_leaves_out_the_older_contract_price_in_another_unit():
    [iron] = [p for p in PRICE_SERIES if p.id == "WB_PRICE_IRON_ORE"]
    assert monthly_prices(sheet_client(), iron) == [(date(2006, 1, 1), 67.2)]


def test_a_changed_unit_or_heading_or_page_stops_the_price():
    gold = next(p for p in PRICE_SERIES if p.id == "WB_PRICE_GOLD")
    other = [ROWS[0], ROWS[1], [None, "($/kg)", "($/dmtu)", "($/kg)"], *ROWS[3:]]
    with pytest.raises(PinkSheetError, match="expected"):
        monthly_prices(sheet_client(other), gold)
    copper = next(p for p in PRICE_SERIES if p.id == "WB_PRICE_COPPER")
    with pytest.raises(PinkSheetError, match="no column"):
        monthly_prices(sheet_client(), copper)
    with pytest.raises(PinkSheetError, match="no link"):
        monthly_prices(sheet_client(page="<p>moved</p>"), gold)


def test_a_price_is_stored_monthly_with_its_dataset_and_release_rule(db_session, monkeypatch):
    seen = []

    def spy(_self, meta, observations, release_of, today):
        seen.append((meta, list(observations), release_of(date(2006, 1, 1)), today))
        return 2

    monkeypatch.setattr(MacroStore, "record_latest", spy)
    [result] = ingest_prices(sheet_client(), db_session, ["WB_PRICE_GOLD"], today=TODAY)
    assert result.error is None and result.rows == 2
    [(meta, observations, released, _)] = seen
    assert (meta.frequency, meta.release_name, meta.country) == ("Monthly", PINK_SHEET, "US")
    assert observations == [(date(2005, 12, 1), 510.1), (date(2006, 1, 1), 549.9)]
    assert released == date(2006, 2, 3)


def test_every_commodity_is_a_market_series_with_a_known_unit_and_an_honest_licence():
    scopes = concept_scopes()
    for s in ENERGY_SERIES:
        assert BY_ID[s.id].dimension == "energy" and scopes[s.concept][0] == "commodity"
        assert classify(s.units, "US", "eia").kind == "other"
        assert licence_reason(s.id, "U.S. Energy Information Administration", None) is None
    for p in PRICE_SERIES:
        assert scopes[p.concept][0] == "market"
        unit = classify(p.units, "US", "worldbank")
        assert (unit.kind, unit.currency) == ("price_per_unit", "USD")
        assert licence_reason(p.id, "World Bank", None)
    line, _ = credit_for("World Bank", None, PINK_SHEET)
    assert line == f"Source: World Bank, {PINK_SHEET}."
