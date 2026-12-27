"""The gap workbook: what QuFin holds and what is still needed, as an Excel file.

`uv run python -m app.cli gap-workbook --out FILE.xlsx` builds it from the coverage matrix, so every
cell comes from the database. Totals are Excel formulas over the cells. What a person knows about a
gap (who must decide, what blocks it) is kept in `docs/gap-notes.csv`, and past totals in
`docs/coverage-history.csv`; neither is typed into the code.

`--check FILE.xlsx` reads the totals Excel calculated and compares them with the database. A file
written here has no calculated values until Excel has opened and saved it once.
"""

import csv
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from app.data.candidates import CANDIDATES
from app.data.match_quality import STAND_IN_NOTE
from app.data.positioning_catalog import COT_CONTRACTS
from app.data.taxonomy import COUNTRIES
from app.jobs.coverage_matrix import Cell

DOCS = Path(__file__).resolve().parents[4] / "docs"
NOTES = DOCS / "gap-notes.csv"
HISTORY = DOCS / "coverage-history.csv"

HELD = ("HAVE", "OVERDUE")
NEEDED = ("GAP", "NOT_LOADED")
NOTE_STATUSES = ("Needs you", "Blocked", "Open")
WAITING = "Waiting for approval"

# The currencies QuFin works on first, in the order they are shown.
MAIN_CURRENCIES = (
    *("USD", "EUR", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD", "SEK", "NOK"),
    *("DKK", "CNY", "HKD", "SGD", "KRW", "INR", "MXN", "BRL", "ZAR", "MYR"),
)
HOME = {"EUR": "EMU", "USD": "USA"}  # the economy a shared currency is judged by
EXCHANGE_RATE, POSITIONS = "Exchange rate", "CoT positions"
# What a currency view needs. Where two concepts are listed, either one answers the need.
FX_INDICATORS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Policy rate", ("policy_rate",)),
    ("3-month yield", ("yield_3m",)),
    ("2-year yield", ("yield_2y",)),
    ("10-year yield", ("yield_10y",)),
    ("Consumer prices", ("consumer_prices",)),
    ("Core consumer prices", ("core_consumer_prices",)),
    ("Producer prices", ("producer_prices", "industrial_producer_prices")),
    ("Real GDP", ("real_gdp",)),
    ("Industrial output", ("industrial_production",)),
    ("Retail sales", ("retail_trade_volume", "retail_food_services_sales")),
    ("Unemployment", ("unemployment_rate",)),
    ("Employment", ("employment",)),
    ("Current account", ("current_account", "current_account_to_gdp")),
    ("Trade balance", ("trade_balance", "merchandise_trade_balance")),
    ("FX reserves", ("fx_reserves",)),
    ("Money supply", ("money_supply",)),
    ("Net foreign assets", ("net_international_investment_position",)),
    ("Real effective rate", ("real_effective_exchange_rate",)),
    ("Central bank assets", ("central_bank_balance_sheet",)),
    ("Business confidence", ("business_confidence",)),
    ("Consumer confidence", ("consumer_sentiment",)),
)
FX_CONCEPTS = dict(FX_INDICATORS)


@dataclass(frozen=True)
class Note:
    list: str  # fx or commodities
    subject: str  # a currency code, or a commodity item
    indicator: str  # empty for a commodity
    status: str
    why: str  # why a commodity item matters; empty for a currency
    note: str


@dataclass(frozen=True)
class Totals:
    indicators: int
    held: int
    needed: int
    fx_main_held: int
    fx_main_needed: int
    fx_other_held: int
    fx_other_needed: int


@dataclass(frozen=True)
class Past:
    day: date
    indicators: int
    held: int


@dataclass(frozen=True)
class CurrencyRow:
    currency: str
    iso3: str
    country: str
    states: tuple[tuple[str, str], ...]  # (indicator, Yes, Yearly, Late, Gap or n/a)

    def count(self, *states: str) -> int:
        return sum(state in states for _, state in self.states)


# --- what is held, from the matrix ------------------------------------------------------------


def read_notes(path: Path = NOTES) -> list[Note]:
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        if None in row or None in row.values():  # a comma outside quotes moves every later field
            raise ValueError(f"{path.name}: {row['subject']}: wrong number of columns")
    notes = [Note(**row) for row in rows]
    for note in notes:
        if note.status not in NOTE_STATUSES or note.list not in ("fx", "commodities"):
            raise ValueError(
                f"{path.name}: {note.subject} {note.indicator}: unknown list or status"
            )
    return notes


def read_history(path: Path = HISTORY) -> list[Past]:
    with path.open(encoding="utf-8", newline="") as handle:
        rows = [
            Past(date.fromisoformat(r["date"]), int(r["indicators"]), int(r["held"]))
            for r in csv.DictReader(handle)
        ]
    return sorted(rows, key=lambda p: p.day)


def record_history(totals: Totals, today: date, path: Path = HISTORY) -> None:
    """Keep today's totals, replacing an earlier count of the same day."""
    rows = [p for p in read_history(path) if p.day != today]
    rows.append(Past(today, totals.indicators, totals.held))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["date", "indicators", "held"])
        writer.writerows([p.day.isoformat(), p.indicators, p.held] for p in sorted(rows, key=_day))


def _day(past: Past) -> date:
    return past.day


def rated_currencies(cells: Iterable[Cell]) -> set[str]:
    """Currencies with a dollar rate in QuFin, and the dollar."""
    pairs = {
        c.concept_key[3:].upper()
        for c in cells
        if c.concept_key.startswith("fx_") and len(c.concept_key) == 9 and c.status in HELD
    }
    return {"USD"} | {p.replace("USD", "", 1) for p in pairs if "USD" in p}


def traded_currencies() -> set[str]:
    """Currencies whose futures positions QuFin holds."""
    known = {c.currency for c in COUNTRIES}
    codes = {c.symbol.replace("USD", "", 1) for c in COT_CONTRACTS if "USD" in c.symbol}
    return {"USD"} | (codes & known)


def main_economies() -> dict[str, str]:
    """ISO3 -> currency of the economy each main currency is judged by, in their order."""
    first: dict[str, str] = {}
    for country in COUNTRIES:
        first.setdefault(country.currency, country.iso3)
    return {HOME.get(k, first[k]): k for k in MAIN_CURRENCIES}


def currency_rows(cells: Sequence[Cell]) -> tuple[list[CurrencyRow], list[CurrencyRow]]:
    """The main currencies, then every other currency of the covered countries."""
    grid = {(c.concept_key, c.iso3): c for c in cells}
    name = {c.iso3: c.country for c in cells}
    rated, traded = rated_currencies(cells), traded_currencies()
    users: dict[str, list[str]] = defaultdict(list)
    for country in COUNTRIES:
        users[country.currency].append(country.iso3)

    def state(concepts: tuple[str, ...], iso3: str) -> str:
        found = [grid[(k, iso3)] for k in concepts if (k, iso3) in grid]
        live = [c for c in found if c.status == "HAVE"]
        if any(c.frequency != "Annual" for c in live):
            return "Yes"
        if live:
            return "Yearly"
        if any(c.status == "OVERDUE" for c in found):
            return "Late"
        return "Gap" if any(c.status in NEEDED for c in found) else "n/a"

    def row(currency: str, iso3: str) -> CurrencyRow:
        rate = "n/a" if currency == "USD" else "Yes" if currency in rated else "Gap"
        states = [(EXCHANGE_RATE, rate), (POSITIONS, "Yes" if currency in traded else "n/a")]
        states += [(label, state(concepts, iso3)) for label, concepts in FX_INDICATORS]
        return CurrencyRow(currency, iso3, name[iso3], tuple(states))

    main = [row(currency, iso3) for iso3, currency in main_economies().items()]
    rest = [
        row(k, iso3) for k in sorted(users) if k not in MAIN_CURRENCIES for iso3 in sorted(users[k])
    ]
    return main, rest


def totals(cells: Sequence[Cell]) -> Totals:
    main, rest = currency_rows(cells)
    return Totals(
        indicators=len({c.concept_key for c in cells}),
        held=sum(c.status in HELD for c in cells),
        needed=sum(c.status in NEEDED for c in cells),
        fx_main_held=sum(r.count("Yes", "Late") for r in main),
        fx_main_needed=sum(r.count("Gap", "Yearly") for r in main),
        fx_other_held=sum(r.count("Yes", "Late") for r in rest),
        fx_other_needed=sum(r.count("Gap", "Yearly") for r in rest),
    )


def stale_notes(cells: Sequence[Cell], notes: Sequence[Note]) -> list[Note]:
    """Currency notes about something that is no longer missing."""
    missing = {
        (row.currency, label)
        for rows in currency_rows(cells)
        for row in rows
        for label, state in row.states
        if state in ("Gap", "Yearly")
    }
    return [n for n in notes if n.list == "fx" and (n.subject, n.indicator) not in missing]


# --- the workbook -----------------------------------------------------------------------------

FONT = "Calibri"
PLAIN, BOLD = Font(name=FONT, size=11), Font(name=FONT, size=11, bold=True)
TITLE = Font(name=FONT, size=14, bold=True)
HEAD = Font(name=FONT, size=11, bold=True, color="FFFFFFFF")
TYPED = Font(name=FONT, size=11, color="FF0000FF")  # a number that is not a formula
REMARK = Font(name=FONT, size=10, italic=True, color="FF595959")


def _fill(colour: str) -> PatternFill:
    return PatternFill("solid", fgColor=colour)


NAVY, RED, GREY = _fill("FF1F3864"), _fill("FFF8B4B4"), _fill("FFEDEDED")
ORANGE, AMBER, YELLOW = _fill("FFF4B183"), _fill("FFFFE699"), _fill("FFFFF2CC")
BLUE, LAVENDER, NONE = _fill("FFDDEBF7"), _fill("FFE4DFEC"), PatternFill()
WRAP = Alignment(wrap_text=True, vertical="top")
MIDDLE = Alignment(horizontal="center", vertical="center")
HEADING = Alignment(wrap_text=True, vertical="center", horizontal="center")
RULED = Border(bottom=Side(style="thin", color="FFD9D9D9"))
COUNT, SHARE = "#,##0", "0%"
STATE_FILL = {"Gap": RED, "n/a": GREY, "Late": ORANGE, "Yearly": YELLOW}
STATUS_FILL = {"Needs you": YELLOW, "Blocked": ORANGE, WAITING: AMBER}
GAP_SHEET = "'Indicators & Gap'!"
FIRST_COUNTRY = 11  # the country columns of the gap sheet start at K

type Value = str | int | None


def _put(
    sheet: Worksheet,
    row: int,
    column: int,
    value: Value,
    font: Font = PLAIN,
    fill: PatternFill | None = None,
    align: Alignment | None = None,
    number: str | None = None,
) -> None:
    cell = sheet.cell(row, column)
    cell.value = value
    cell.font = font
    if fill is not None:
        cell.fill = fill
    if align is not None:
        cell.alignment = align
    if number is not None:
        cell.number_format = number


def _head(sheet: Worksheet, row: int, labels: Sequence[str], height: int = 32) -> None:
    for column, label in enumerate(labels, 1):
        _put(sheet, row, column, label, HEAD, NAVY, HEADING)
    sheet.row_dimensions[row].height = height


def _widths(sheet: Worksheet, widths: Sequence[int], first: int = 1) -> None:
    for column, width in enumerate(widths, first):
        sheet.column_dimensions[get_column_letter(column)].width = width


def _share(held: str, needed: str) -> str:
    return f"=IF({held}+{needed}=0,0,{held}/({held}+{needed}))"


def _long_day(day: date) -> str:
    return f"{day.day} {day:%b %Y}"


class _Book:
    """Builds the sheets; later sheets refer to rows that earlier ones recorded."""

    def __init__(
        self,
        cells: Sequence[Cell],
        staged: dict[tuple[str, str], list[str]],
        notes: Sequence[Note],
        past: Past | None,
        today: date,
    ) -> None:
        self.cells, self.staged, self.notes = cells, staged, notes
        self.past, self.today = past, today
        self.grid = {(c.concept_key, c.iso3): c for c in cells}
        self.names = {c.iso3: c.country for c in cells}
        self.isos = sorted(self.names)
        self.concept: dict[str, Cell] = {}
        for c in cells:
            self.concept.setdefault(c.concept_key, c)
        self.keys = sorted(
            self.concept, key=lambda k: (self.concept[k].pillar, self.concept[k].indicator)
        )
        self.last = len(self.keys) + 1
        self.main, self.rest = currency_rows(cells)
        self.book = Workbook()
        self.summary = self.book.active
        self.summary.title = "Summary"
        self.sheets = {
            name: self.book.create_sheet(name)
            for name in (
                *("FX Gap", "Commodities", "FX Still Needed", "Countries"),
                *("Indicators & Gap", "Country names", "Match quality"),
            )
        }

    def build(self) -> Workbook:
        self.gap_sheet()
        self.name_sheets()
        self.country_sheet()
        fx_totals = self.fx_sheet()
        fx_last = self.fx_needed_sheet()
        commodity_rows = self.commodity_sheet()
        self.summary_sheet(fx_totals, fx_last, commodity_rows)
        for sheet in self.book.worksheets:
            portrait = sheet.title in ("Summary", "Countries", "Country names")
            sheet.sheet_view.showGridLines = sheet.title in ("Indicators & Gap", "FX Gap")
            sheet.page_setup.orientation = "portrait" if portrait else "landscape"
            sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight = 1, 0
            sheet.sheet_properties.pageSetUpPr.fitToPage = True
        return self.book

    def gap_sheet(self) -> None:
        sheet = self.sheets["Indicators & Gap"]
        labels = ["Indicator", "Key", "Pillar", "Countries with it", "Still needed", "Sources"]
        labels += ["Frequencies", "Earliest first data point", "Latest data point", ""]
        _head(sheet, 1, [*labels, *self.isos], height=36)
        sheet["J1"].fill = NONE
        a = get_column_letter(FIRST_COUNTRY)
        z = get_column_letter(FIRST_COUNTRY + len(self.isos) - 1)
        for n, key in enumerate(self.keys, 2):
            row = [self.grid[(key, iso)] for iso in self.isos]
            held = [c for c in row if c.status in HELD]
            values: list[Value] = [
                self.concept[key].indicator,
                key,
                self.concept[key].pillar,
                f"=SUMPRODUCT(--(LEN({a}{n}:{z}{n})=3))",
                f"=COUNTBLANK({a}{n}:{z}{n})",
                ", ".join(sorted({c.source for c in held if c.source})),
                ", ".join(sorted({c.frequency for c in held if c.frequency})),
                min((c.first_period for c in held if c.first_period), default=""),
                max((c.last_period for c in held if c.last_period), default=""),
            ]
            for column, value in enumerate(values, 1):
                _put(sheet, n, column, value)
            for column, cell in enumerate(row, FIRST_COUNTRY):
                self.gap_cell(sheet, n, column, cell)
        self.gap_legend(sheet)
        _widths(sheet, (40, 28, 14, 10, 9, 30, 24, 14, 13, 3, *([7] * len(self.isos))))
        sheet.freeze_panes = "B2"
        sheet.auto_filter.ref = f"A1:{z}{self.last}"

    def gap_cell(self, sheet: Worksheet, row: int, column: int, cell: Cell) -> None:
        text, fill = None, NONE
        if cell.status == "NOT_APPLICABLE":
            text, fill = "–", GREY
        elif cell.status in NEEDED:
            waiting = cell.status == "NOT_LOADED" or (cell.concept_key, cell.iso3) in self.staged
            fill = AMBER if waiting else RED
        else:
            text = cell.iso3
            proxy = {"CLOSE_PROXY": BLUE, "WEAK_PROXY": LAVENDER}.get(cell.match_quality, NONE)
            fill = ORANGE if cell.status == "OVERDUE" else proxy
        _put(sheet, row, column, text, fill=fill, align=MIDDLE)

    def gap_legend(self, sheet: Worksheet) -> None:
        start = self.last + 2
        _put(sheet, start, 1, "Legend (cells in the country columns)", BOLD)
        legend: tuple[tuple[str | None, PatternFill, str], ...] = (
            ("XXX", NONE, "Country code, no colour: in QuFin, same definition as the indicator"),
            (None, ORANGE, "Country code, orange: in QuFin, but the publisher is late"),
            (None, AMBER, "Amber, empty: found, but not live yet. Still counted as needed"),
            (None, RED, "Red, empty: not in QuFin yet"),
            ("–", GREY, "Grey with a dash: does not apply to this country"),
            (None, BLUE, "Country code, blue: a close proxy (same idea, other scope or unit)"),
            (None, LAVENDER, "Country code, lavender: a weak proxy (another measure standing in)"),
        )
        for n, (text, fill, meaning) in enumerate(legend, start + 1):
            _put(sheet, n, FIRST_COUNTRY, text, fill=fill, align=MIDDLE)
            _put(sheet, n, FIRST_COUNTRY + 1, meaning)
        _put(sheet, start + 1, 1, "PPI row, blue cells", BOLD)
        _put(sheet, start + 2, 1, STAND_IN_NOTE)

    def name_sheets(self) -> None:
        sheet = self.sheets["Country names"]
        _head(sheet, 1, ["ISO-3", "Country or territory"])
        for n, iso in enumerate(self.isos, 2):
            _put(sheet, n, 1, iso)
            _put(sheet, n, 2, self.names[iso])
        _widths(sheet, (10, 44))
        sheet.freeze_panes = "A2"
        sheet = self.sheets["Match quality"]
        labels = ["Indicator", "Country", "Series", "Match", "Difference from the shared indicator"]
        _head(sheet, 1, labels)
        proxies = [
            c
            for c in sorted(self.cells, key=lambda c: (c.indicator, c.iso3))
            if c.status in HELD and c.match_quality in ("CLOSE_PROXY", "WEAK_PROXY")
        ]
        for n, c in enumerate(proxies, 2):
            values = (c.indicator, c.iso3, c.series_id, c.match_quality, c.match_note)
            for column, value in enumerate(values, 1):
                _put(sheet, n, column, value, align=WRAP)
        _widths(sheet, (34, 9, 34, 14, 110))
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = f"A1:E{len(proxies) + 1}"

    def country_sheet(self) -> None:
        sheet = self.sheets["Countries"]
        _head(sheet, 1, ["ISO-3", "Country", "In QuFin", "Still needed", "Covered"])
        for n, iso in enumerate(self.isos, 2):
            column = get_column_letter(FIRST_COUNTRY + n - 2)
            cells = f"{GAP_SHEET}{column}$2:{column}${self.last}"
            _put(sheet, n, 1, iso)
            _put(sheet, n, 2, self.names[iso])
            _put(sheet, n, 3, f"=COUNTIF({cells},A{n})", number=COUNT)
            _put(sheet, n, 4, f"=COUNTBLANK({cells})", number=COUNT)
            _put(sheet, n, 5, _share(f"C{n}", f"D{n}"), number=SHARE)
        _widths(sheet, (9, 44, 10, 13, 11))
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = f"A1:E{len(self.isos) + 1}"

    def fx_sheet(self) -> list[tuple[str, str]]:
        """Both currency tables; returns the cells holding each one's two totals."""
        sheet = self.sheets["FX Gap"]
        _put(sheet, 1, 1, "FX coverage by currency", TITLE)
        remark = (
            "Yes = in QuFin, monthly, quarterly or more often. Yearly = only once a year (counted "
            "as still needed). Late = in QuFin, publisher is late. Gap = not in QuFin. "
            "n/a = does not exist, or QuFin does not follow it, for this currency."
        )
        _put(sheet, 2, 1, remark, REMARK)
        found, row = [], 4
        for title, rows in (
            ("A. The 20 main currencies", self.main),
            ("B. Other currencies of the covered countries", self.rest),
        ):
            total = self.fx_table(sheet, row, title, rows)
            held = get_column_letter(4 + len(rows[0].states))
            needed = get_column_letter(5 + len(rows[0].states))
            found.append((f"='FX Gap'!{held}{total}", f"='FX Gap'!{needed}{total}"))
            row = total + 4
        _widths(sheet, (13, 26, 7, *([14] * (len(self.main[0].states) + 3))))
        sheet.freeze_panes = "D4"
        return found

    def fx_table(self, sheet: Worksheet, row: int, title: str, rows: Sequence[CurrencyRow]) -> int:
        labels = [label for label, _ in rows[0].states]
        head = ["Currency", "Economy", "ISO-3", *labels, "In QuFin", "Still needed", "Covered"]
        _put(sheet, row, 1, title, BOLD)
        _head(sheet, row + 1, head, height=48)
        start, end = row + 2, row + 1 + len(rows)
        total, after = end + 1, 4 + len(labels)
        a, z = get_column_letter(4), get_column_letter(after - 1)
        held, needed = get_column_letter(after), get_column_letter(after + 1)
        for n, item in enumerate(rows, start):
            _put(sheet, n, 1, item.currency, BOLD)
            _put(sheet, n, 2, item.country)
            _put(sheet, n, 3, item.iso3, align=MIDDLE)
            for column, (_, state) in enumerate(item.states, 4):
                _put(sheet, n, column, state, fill=STATE_FILL.get(state), align=MIDDLE)
            line = f"{a}{n}:{z}{n}"
            has = f'=COUNTIF({line},"Yes")+COUNTIF({line},"Late")'
            lacks = f'=COUNTIF({line},"Gap")+COUNTIF({line},"Yearly")'
            _put(sheet, n, after, has, align=MIDDLE)
            _put(sheet, n, after + 1, lacks, align=MIDDLE)
            share = _share(f"{held}{n}", f"{needed}{n}")
            _put(sheet, n, after + 2, share, align=MIDDLE, number=SHARE)
        for n, label, states in (
            (total, "In QuFin", ("Yes", "Late")),
            (total + 1, "Still needed", ("Gap", "Yearly")),
        ):
            _put(sheet, n, 1, label, BOLD)
            for column in range(4, after):
                c = get_column_letter(column)
                parts = "+".join(f'COUNTIF({c}{start}:{c}{end},"{state}")' for state in states)
                _put(sheet, n, column, f"={parts}", BOLD, align=MIDDLE)
        for column, c in ((after, held), (after + 1, needed)):
            _put(sheet, total, column, f"=SUM({c}{start}:{c}{end})", BOLD, None, MIDDLE, COUNT)
        share = _share(f"{held}{total}", f"{needed}{total}")
        _put(sheet, total, after + 2, share, BOLD, None, MIDDLE, SHARE)
        return total

    def fx_needed_sheet(self) -> int:
        """One row per missing item of the main currencies; returns the last row."""
        sheet = self.sheets["FX Still Needed"]
        known = {(n.subject, n.indicator): n for n in self.notes if n.list == "fx"}
        _put(sheet, 1, 1, "What is still needed for the 20 main currencies", TITLE)
        remark = (
            'One row per missing item. "Open" means no source has been settled yet; the last '
            "column is where to look first, not a promise that it is published there."
        )
        _put(sheet, 2, 1, remark, REMARK)
        labels = ["Currency", "Economy", "Indicator", "Now", "Status", "What we know"]
        _head(sheet, 4, [*labels, "Where to look first"])
        n = 4
        for row in self.main:
            for label, state in row.states:
                if state not in ("Gap", "Yearly"):
                    continue
                n += 1
                concepts = FX_CONCEPTS.get(label, ())
                note = known.get((row.currency, label))
                status, text = (note.status, note.note) if note else ("Open", "")
                waiting = [i for k in concepts for i in self.staged.get((k, row.iso3), [])]
                if waiting and status == "Open":
                    status = WAITING
                    text = f"{text} Loaded for review, not shown yet: {', '.join(waiting)}".strip()
                if not text:
                    text = "No source settled yet."
                    if state == "Yearly":
                        text = "In QuFin once a year only; a quarterly source or better is needed."
                portals = [self.grid[(k, row.iso3)].tier3_portal for k in concepts]
                portal = next((p for p in portals if p), "").split(";")[0]
                values = (row.currency, row.country, label, state, status, text, portal)
                for column, value in enumerate(values, 1):
                    _put(sheet, n, column, value, align=WRAP)
                    sheet.cell(n, column).border = RULED
                sheet.cell(n, 5).fill = STATUS_FILL.get(status, NONE)
        _widths(sheet, (10, 18, 22, 9, 21, 70, 48))
        sheet.freeze_panes = "A5"
        sheet.auto_filter.ref = f"A4:G{n}"
        return max(n, 5)

    def commodity_sheet(self) -> tuple[str, str]:
        """What is held and what is missing; returns the formulas that count each."""
        sheet = self.sheets["Commodities"]
        _put(sheet, 1, 1, "Commodities: what QuFin has and what is still needed", TITLE)
        remark = "World markets, so they are not counted country by country."
        _put(sheet, 2, 1, remark, REMARK)
        _put(sheet, 4, 1, "A. In QuFin", BOLD)
        _head(sheet, 5, ["Indicator", "Series", "Source", "Frequency", "First", "Latest"])
        held = [
            c
            for c in sorted(self.cells, key=lambda c: (c.pillar, c.indicator))
            if c.scope in ("commodity", "market")
            and c.status in HELD
            and not c.concept_key.startswith("fx_")
        ]
        for n, c in enumerate(held, 6):
            values = (
                c.indicator,
                c.series_id,
                c.source,
                c.frequency,
                c.first_period,
                c.last_period,
            )
            for column, value in enumerate(values, 1):
                _put(sheet, n, column, value)
        row = 7 + len(held)
        _put(sheet, row, 1, "B. Still needed", BOLD)
        _head(sheet, row + 1, ["Indicator", "Why it matters", "Status", "What we know"])
        wanted = [n for n in self.notes if n.list == "commodities"]
        for n, item in enumerate(wanted, row + 2):
            for column, value in enumerate((item.subject, item.why, item.status, item.note), 1):
                _put(sheet, n, column, value, align=WRAP)
                sheet.cell(n, column).border = RULED
            sheet.cell(n, 3).fill = STATUS_FILL.get(item.status, NONE)
        _widths(sheet, (46, 46, 14, 60, 13, 13))
        return (
            f"=COUNTA(Commodities!B6:B{max(6, 5 + len(held))})",
            f"=COUNTA(Commodities!A{row + 2}:A{max(row + 2, row + 1 + len(wanted))})",
        )

    def summary_sheet(
        self, fx: Sequence[tuple[str, str]], fx_last: int, commodities: tuple[str, str]
    ) -> None:
        sheet, last = self.summary, self.last
        _put(sheet, 1, 1, "QuFin data coverage", TITLE)
        remark = f"{_long_day(self.today)}, from the QuFin database. Black numbers are formulas."
        _put(sheet, 2, 1, remark, REMARK)
        _head(sheet, 4, ["", "In QuFin", "Still needed", "Covered"])
        held, needed = f"{GAP_SHEET}D2:D{last}", f"{GAP_SHEET}E2:E{last}"
        lines = (
            ("FX: the 20 main currencies", *fx[0]),
            ("FX: other currencies", *fx[1]),
            ("Overall: all indicators, all countries", f"=SUM({held})", f"=SUM({needed})"),
        )
        for n, (label, has, lacks) in enumerate(lines, 5):
            _put(sheet, n, 1, label, BOLD)
            _put(sheet, n, 2, has, number=COUNT)
            _put(sheet, n, 3, lacks, number=COUNT)
            _put(sheet, n, 4, _share(f"B{n}", f"C{n}"), number=SHARE)
        # Beside the total, so the gaps closed without new data are never read as new data.
        closed = f"COUNTIF('Match quality'!E2:E{len(self.cells) + 1},\"{STAND_IN_NOTE[:40]}*\")"
        _put(sheet, 7, 5, f'={closed}&" gaps closed via close match, no new data loaded"', REMARK)
        label = "Of those still needed: indicators that three countries or fewer have"
        _put(sheet, 8, 1, label)
        _put(sheet, 8, 3, f'=SUMIFS({needed},{held},"<=3")', number=COUNT)
        _put(sheet, 9, 1, "Commodities: series in QuFin, and items still needed")
        _put(sheet, 9, 2, commodities[0], number=COUNT)
        _put(sheet, 9, 3, commodities[1], number=COUNT)
        n = self.since(sheet, 11)
        n = self.by_group(sheet, n + 1)
        _put(sheet, n + 1, 1, "The 20 main currencies: still needed by status", BOLD)
        _head(sheet, n + 2, ["Status", "Items"])
        n += 2
        statuses = (WAITING, *NOTE_STATUSES)
        for status in statuses:
            n += 1
            _put(sheet, n, 1, status)
            formula = f"=COUNTIF('FX Still Needed'!E$5:E${fx_last},A{n})"
            _put(sheet, n, 2, formula, number=COUNT)
        n += 1
        _put(sheet, n, 1, "Total", BOLD)
        _put(sheet, n, 2, f"=SUM(B{n - len(statuses)}:B{n - 1})", BOLD, number=COUNT)
        _put(sheet, n + 2, 1, "How to read it", BOLD)
        for text in READING:
            _put(sheet, n + 3, 1, text)
            n += 1
        _widths(sheet, (64, 14, 14, 14, 14))

    def since(self, sheet: Worksheet, row: int) -> int:
        """The change since the last recorded totals; returns the next free row."""
        if self.past is None:
            return row
        _put(sheet, row, 1, f"Since {_long_day(self.past.day)}", BOLD)
        then, now = _long_day(self.past.day), _long_day(self.today)
        _head(sheet, row + 1, ["", then, now, "Change"])
        for n, (label, old, new) in enumerate(
            (
                ("Indicators", self.past.indicators, f"=COUNTA({GAP_SHEET}B2:B{self.last})"),
                ("Country and indicator pairs in QuFin", self.past.held, "=B7"),
            ),
            row + 2,
        ):
            _put(sheet, n, 1, label)
            _put(sheet, n, 2, old, TYPED, number=COUNT)
            _put(sheet, n, 3, new, number=COUNT)
            _put(sheet, n, 4, f"=C{n}-B{n}", number="+#,##0;-#,##0;0")
        return row + 4

    def by_group(self, sheet: Worksheet, row: int) -> int:
        _put(sheet, row, 1, "Overall, by group", BOLD)
        _head(sheet, row + 1, ["Group", "In QuFin", "Still needed", "Covered", "Indicators"])
        group = f"{GAP_SHEET}C$2:C${self.last}"
        start = n = row + 2
        for pillar in sorted({c.pillar for c in self.concept.values()}):
            _put(sheet, n, 1, pillar.capitalize())
            for column, c in ((2, "D"), (3, "E")):
                formula = f"=SUMIFS({GAP_SHEET}{c}$2:{c}${self.last},{group},A{n})"
                _put(sheet, n, column, formula, number=COUNT)
            _put(sheet, n, 4, _share(f"B{n}", f"C{n}"), number=SHARE)
            _put(sheet, n, 5, f"=COUNTIF({group},A{n})", number=COUNT)
            n += 1
        _put(sheet, n, 1, "Total", BOLD)
        for column, c in ((2, "B"), (3, "C"), (5, "E")):
            _put(sheet, n, column, f"=SUM({c}{start}:{c}{n - 1})", BOLD, number=COUNT)
        _put(sheet, n, 4, _share(f"B{n}", f"C{n}"), BOLD, number=SHARE)
        return n + 1


READING = (
    "In QuFin means loaded, live and in use. A series whose publisher is late (orange) counts.",
    "Still needed means no live series. Series found but not live yet (amber) count as needed.",
    "A pair is one indicator for one country. Pairs that cannot exist are left out.",
    "Indicators that three countries or fewer have are mostly US-style reports, rare elsewhere.",
    "Energy and Markets list only what QuFin already has: see the Commodities sheet for the rest.",
    "In the FX sheet, where QuFin follows two versions of an indicator, either one counts.",
)


def staged_series(staged_ids: set[str], cells: Iterable[Cell]) -> dict[tuple[str, str], list[str]]:
    """The series waiting for approval, by concept and ISO-3 country."""
    iso3 = {c.iso2: c.iso3 for c in COUNTRIES}
    known = {c.iso3 for c in cells}
    out: dict[tuple[str, str], list[str]] = defaultdict(list)
    for candidate in CANDIDATES:
        place = iso3.get(candidate.country, candidate.country)
        if candidate.id in staged_ids and place in known:
            out[(candidate.concept, place)].append(candidate.id)
    return dict(out)


def build(
    cells: Sequence[Cell],
    staged_ids: set[str],
    today: date,
    notes: Sequence[Note] | None = None,
    history: Sequence[Past] | None = None,
) -> Workbook:
    notes = read_notes() if notes is None else notes
    history = read_history() if history is None else history
    past = max((p for p in history if p.day < today), key=_day, default=None)
    return _Book(cells, staged_series(staged_ids, cells), notes, past, today).build()


def check(path: Path, cells: Sequence[Cell]) -> list[str]:
    """Where the totals calculated in the file differ from the database; empty when they agree."""
    book = load_workbook(path, data_only=True)
    problems = []
    formulas = load_workbook(path)
    for sheet in formulas.worksheets:
        values = book[sheet.title]
        for line in sheet.iter_rows():
            for cell in line:
                if not (isinstance(cell.value, str) and cell.value.startswith("=")):
                    continue
                value = values[cell.coordinate].value
                if value is None:
                    return ["not calculated yet: open the file in Excel, save it and check again"]
                if isinstance(value, str) and value.startswith("#"):
                    problems.append(f"{sheet.title}!{cell.coordinate}: {value}")
    want, summary = totals(cells), book["Summary"]
    for address, expected, label in (
        ("B5", want.fx_main_held, "main currencies, in QuFin"),
        ("C5", want.fx_main_needed, "main currencies, still needed"),
        ("B6", want.fx_other_held, "other currencies, in QuFin"),
        ("C6", want.fx_other_needed, "other currencies, still needed"),
        ("B7", want.held, "overall, in QuFin"),
        ("C7", want.needed, "overall, still needed"),
    ):
        if summary[address].value != expected:
            problems.append(f"{label}: file {summary[address].value}, database {expected}")
    return problems
