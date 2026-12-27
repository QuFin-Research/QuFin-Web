"""The gap workbook says what the coverage matrix says, and its check catches a wrong total."""

from datetime import date

import pytest
from openpyxl import load_workbook

from app.data.taxonomy import COUNTRIES
from app.jobs import gap_workbook as gw
from app.jobs.coverage_matrix import Cell

TODAY = date(2026, 12, 26)
CONCEPTS = [k for _, concepts in gw.FX_INDICATORS for k in concepts]


def cell(concept: str, iso3: str, status: str = "GAP", **fields: str) -> Cell:
    names = {c.iso3: c.name for c in COUNTRIES}
    blank = dict.fromkeys(("series_id", "source", "frequency", "first_period", "last_period"), "")
    values = {**blank, "tier3_portal": "Office; more", "pillar": "GROWTH", **fields}
    scope = "market" if concept.startswith(("fx_", "gold")) else "global"
    return Cell(concept, concept, iso3, names[iso3], scope, status, **values)  # type: ignore[arg-type]


@pytest.fixture
def cells() -> list[Cell]:
    """Every currency indicator for every country, nearly all missing."""
    held = {
        ("policy_rate", "USA"): ("HAVE", "Daily"),
        ("policy_rate", "GBR"): ("OVERDUE", "Daily"),
        ("real_gdp", "MYS"): ("HAVE", "Annual"),
        ("industrial_producer_prices", "JPN"): ("HAVE", "Monthly"),
        ("yield_2y", "NOR"): ("NOT_LOADED", ""),
        ("money_supply", "HKG"): ("NOT_APPLICABLE", ""),
    }
    out = []
    for concept in CONCEPTS:
        for country in COUNTRIES:
            status, frequency = held.get((concept, country.iso3), ("GAP", ""))
            out.append(cell(concept, country.iso3, status, frequency=frequency))
    for concept, iso3 in (("fx_eurusd", "USA"), ("gold_price", "USA")):
        for country in COUNTRIES:
            status = "HAVE" if country.iso3 == iso3 else "NOT_APPLICABLE"
            out.append(cell(concept, country.iso3, status, series_id=concept, frequency="Daily"))
    return out


def states(cells: list[Cell], currency: str) -> dict[str, str]:
    main, rest = gw.currency_rows(cells)
    return dict(next(r for r in (*main, *rest) if r.currency == currency).states)


def test_a_currency_row_says_what_is_held(cells):
    assert states(cells, "USD")["Policy rate"] == "Yes"
    assert states(cells, "GBP")["Policy rate"] == "Late"
    assert states(cells, "MYR")["Real GDP"] == "Yearly"
    assert states(cells, "JPY")["Producer prices"] == "Yes"  # the second of two versions
    assert states(cells, "NOK")["2-year yield"] == "Gap"  # in the catalog, not loaded
    assert states(cells, "HKD")["Money supply"] == "n/a"
    assert states(cells, "EUR")["Exchange rate"] == "Yes"
    assert states(cells, "SEK")["Exchange rate"] == "Gap"
    assert states(cells, "USD")["Exchange rate"] == "n/a"
    assert states(cells, "EUR")["CoT positions"] == "Yes"
    assert states(cells, "SEK")["CoT positions"] == "n/a"


def test_every_main_currency_is_judged_by_its_own_economy(cells):
    main, rest = gw.currency_rows(cells)
    assert [r.currency for r in main] == list(gw.MAIN_CURRENCIES)
    home = {r.currency: r.iso3 for r in main}
    assert (home["USD"], home["EUR"], home["CHF"], home["AUD"]) == ("USA", "EMU", "CHE", "AUS")
    assert not {r.currency for r in rest} & set(gw.MAIN_CURRENCIES)


def test_totals_count_a_late_series_as_held_and_an_unloaded_one_as_needed(cells):
    done = gw.totals(cells)
    assert done.held == 6
    assert done.needed == len(CONCEPTS) * len(COUNTRIES) - 5
    assert done.indicators == len(set(CONCEPTS)) + 2


def test_the_workbook_marks_each_cell(cells, tmp_path):
    notes = [
        gw.Note("fx", "NOK", "2-year yield", "Needs you", "", "The owner decides."),
        gw.Note("commodities", "Crop stocks", "", "Open", "Grain prices", "Not checked."),
    ]
    past = [gw.Past(date(2026, 12, 19), 20, 3), gw.Past(TODAY, 99, 99)]
    path = tmp_path / "gap.xlsx"
    gw.build(cells, set(), TODAY, notes, past).save(path)
    book = load_workbook(path)
    sheet = book["Indicators & Gap"]
    head = [c.value for c in sheet[1]]
    keys = {sheet.cell(n, 2).value: n for n in range(2, sheet.max_row + 1)}

    def shown(concept: str, iso3: str) -> tuple[str | None, str]:
        found = sheet.cell(keys[concept], head.index(iso3) + 1)
        return found.value, found.fill.fgColor.rgb

    assert shown("policy_rate", "USA")[0] == "USA"
    assert shown("policy_rate", "GBR") == ("GBR", gw.ORANGE.fgColor.rgb)
    assert shown("policy_rate", "FRA") == (None, gw.RED.fgColor.rgb)
    assert shown("yield_2y", "NOR") == (None, gw.AMBER.fgColor.rgb)
    assert shown("money_supply", "HKG") == ("–", gw.GREY.fgColor.rgb)
    needed = [[c.value for c in row] for row in book["FX Still Needed"].iter_rows(min_row=5)]
    assert [
        "NOK",
        "Norway",
        "2-year yield",
        "Gap",
        "Needs you",
        "The owner decides.",
        "Office",
    ] in (needed)
    assert len(needed) == gw.totals(cells).fx_main_needed
    assert "Crop stocks" in [c.value for c in book["Commodities"]["A"]]
    assert "gold_price" in [c.value for c in book["Commodities"]["A"]]
    text = [c.value for c in book["Summary"]["A"]]
    assert "Since 19 Dec 2026" in text  # not today's own count
    assert "gaps closed via close match, no new data loaded" in book["Summary"]["E7"].value
    assert gw.STAND_IN_NOTE in [c.value for c in sheet["A"]]


def test_the_check_wants_calculated_totals_that_match(cells, tmp_path):
    path = tmp_path / "gap.xlsx"
    book = gw.build(cells, set(), TODAY, [], [])
    book.save(path)
    assert "not calculated yet" in gw.check(path, cells)[0]
    # Stand in for Excel: put the right totals where the formulas were, then one wrong one.
    done = gw.totals(cells)
    for sheet in book.worksheets:
        for row in sheet.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("="):
                    c.value = 0
    summary = book["Summary"]
    summary["B5"], summary["C5"] = done.fx_main_held, done.fx_main_needed
    summary["B6"], summary["C6"] = done.fx_other_held, done.fx_other_needed
    summary["B7"], summary["C7"] = done.held, done.needed
    book.save(path)
    assert gw.check(path, cells) == []
    summary["B7"] = done.held + 1
    book.save(path)
    assert gw.check(path, cells) == [
        f"overall, in QuFin: file {done.held + 1}, database {done.held}"
    ]


def test_a_note_about_a_filled_gap_is_reported(cells):
    notes = [
        gw.Note("fx", "USD", "Policy rate", "Open", "", "x"),
        gw.Note("fx", "NOK", "2-year yield", "Open", "", "x"),
    ]
    assert gw.stale_notes(cells, notes) == notes[:1]


def test_the_projects_own_notes_and_history_can_be_read():
    labels = {label for label, _ in gw.FX_INDICATORS} | {gw.EXCHANGE_RATE, gw.POSITIONS}
    for note in gw.read_notes():
        assert note.note
        if note.list == "fx":
            assert note.subject in gw.MAIN_CURRENCIES
            assert note.indicator in labels
    assert gw.read_history()


def test_a_note_with_a_stray_comma_is_named(tmp_path):
    path = tmp_path / "notes.csv"
    path.write_text(
        "list,subject,indicator,status,why,note\nfx,NOK,Employment,Open,,one, two\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="NOK: wrong number of columns"):
        gw.read_notes(path)


def test_a_day_is_recorded_once(tmp_path):
    path = tmp_path / "history.csv"
    path.write_text("date,indicators,held\n2026-12-19,136,2071\n2026-12-26,1,1\n", encoding="utf-8")
    gw.record_history(gw.Totals(184, 2412, 3971, 0, 0, 0, 0), TODAY, path)
    assert gw.read_history(path) == [
        gw.Past(date(2026, 12, 19), 136, 2071),
        gw.Past(TODAY, 184, 2412),
    ]
