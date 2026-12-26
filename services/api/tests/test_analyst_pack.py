"""The analyst pack repeats the database exactly, hides nothing late, and a brief's numbers are
checked against it (rules 4, 8, 11)."""

from datetime import date

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.jobs import analyst_pack as ap
from app.stores.macro import MacroSeriesRow
from tests.test_macro_api import db_session, ingested  # noqa: F401  (shared fixtures)

US = ap.find_country("usa")


def pack(session, today: date) -> str:
    return ap.country_pack(session, US, today)


def row(text: str, series_id: str) -> str:
    return next(line for line in text.splitlines() if f"`{series_id}` | " in line)


@pytest.fixture
def stored(db_session, ingested):  # noqa: F811
    """The newest value and period of the one series the fixtures load."""
    query = (
        "select period, value from macro_observations where series_id = 'UNRATE' "
        "and realtime_end = '9999-12-31' order by period desc limit 1"
    )
    period, value = db_session.execute(text(query)).one()
    return date.fromisoformat(str(period)[:10]), value


def test_a_pack_repeats_the_stored_value_with_its_period_and_unit(db_session, stored):  # noqa: F811
    period, value = stored
    line = row(pack(db_session, period), "UNRATE")
    assert f"| {ap.number(value)} ({period:%Y-%m}) |" in line
    assert db_session.get(MacroSeriesRow, "UNRATE").units in line


def test_late_data_is_marked_and_listed(db_session, stored):  # noqa: F811
    assert row(pack(db_session, stored[0]), "UNRATE").endswith("| on time |")
    later = pack(db_session, date(stored[0].year + 1, 12, 1))
    assert "| LATE " in row(later, "UNRATE")
    assert "- `UNRATE` (" in later.split("## Late or not to be used")[1].split("## Not held")[0]


def test_what_is_not_held_is_listed_without_a_figure(db_session, stored):  # noqa: F811
    missing = pack(db_session, stored[0]).split("## Not held")[1].split("## ")[0]
    assert "- 10-Year Government Bond Yield" in missing
    assert not [n for line in missing.splitlines()[1:] for n in ap._values(line) if n > 100]


def test_the_pack_cannot_write(db_session, ingested):  # noqa: F811
    ap.read_only(db_session)
    with pytest.raises(OperationalError):
        db_session.execute(text("update macro_series set title = 'x'"))
    db_session.rollback()
    db_session.execute(text("PRAGMA query_only = OFF"))


def test_very_large_numbers_are_written_in_full_and_can_be_shortened_in_words():
    assert ap.number(-1.3127474705e12) == "-1312747470500"
    assert ap.number(0.00001) == "1e-05" and ap.number(2.4) == "2.4"
    pack = "| Net position | `NIIP_X` | -1312747470500 |"
    for right in ("-1.313 trillion", "-1,312.7 billion"):
        assert not ap.check_brief(f"`NIIP_X` is {right}", pack)
    for wrong in ("-1.313 billion", "-1.313", "-1.413 trillion", "12"):
        assert ap.check_brief(f"`NIIP_X` is {wrong}", pack)


@pytest.mark.parametrize(
    ("unit", "right", "wrong"),
    [
        ("Millions of US dollars", "614 billion", "614 million"),
        ("Billions of Yen", "614,032 billion", "614 billion"),
        ("100 Millions of Yen", "61.4 trillion", "614 billion"),
        ("Thousands of Persons", "614 million", "614 thousand"),
    ],
)
def test_a_changed_scale_must_fit_the_unit_of_the_row(unit, right, wrong):
    pack = f"| Reserves | `RES_X` | 614032.1 | {unit} |"
    assert not ap.check_brief(f"`RES_X` is {right}", pack)
    assert ap.check_brief(f"`RES_X` is {wrong}", pack)


def test_an_unknown_country_is_refused():
    with pytest.raises(ValueError, match="XYZ"):
        ap.find_country("XYZ")


# --- starts -----------------------------------------------------------------------------------

FIRST = date(2004, 1, 1)


@pytest.mark.parametrize(
    ("reason", "declared", "audit", "verdict"),
    [
        ("The office began the survey then.", None, "", "explained"),
        ("OPEN: the office gives no reason", FIRST, "", "OPEN"),
        ("", FIRST, "", "checked"),
        ("No value for October 2025: not published.", None, "", "NOT EXPLAINED"),
        ("Only year ends to 2006: the file has no more.", FIRST, "", "checked"),
        ("", date(1995, 1, 1), "", "NOT EXPLAINED"),  # the source offers more than QuFin holds
        ("", None, "an older table exists", "NOT DECLARED"),
        ("", None, "", "NOT EXPLAINED"),
    ],
)
def test_a_start_is_explained_only_by_what_is_recorded(reason, declared, audit, verdict):
    assert ap.judge_start(FIRST, reason, declared, "evidence", audit)[0] == verdict


def test_a_planted_late_start_is_reported(db_session, ingested):  # noqa: F811
    planted = db_session.get(MacroSeriesRow, "UNRATE")
    planted.first_period, planted.declared_first = FIRST, None
    db_session.commit()
    found = ap.coverage_pack(db_session, date(2026, 12, 26), {})
    listed = found.split("## Starts after 1990")[1].split("## Periods missing")[0]
    assert "| `UNRATE` | 2004-01-01 | NOT EXPLAINED |" in listed


# --- the check of a brief ---------------------------------------------------------------------

PACK = """
| CPI | `CPI_X` | 2.23214 (2026-09) | 1.9625 (2026-08) | 1m 0.27 in its unit | Percent |
| Debt | `DEBT_X` | -11080 (2026-10) | 1633159 (2026-09) | 1y 0.9 % | Index, 2015=100 |
"""


@pytest.mark.parametrize(
    "line",
    [
        "Inflation was 2.2% in 2026-09 (`CPI_X`), up 0.27 points in 1m.",
        "The balance was a deficit of 11,080 in October 2026 (`DEBT_X`).",
        "1. Debt was 1,633,159 on 5 October 2026 (`DEBT_X`), see rule 39.",
        "The 10-year yield is missing: QuFin does not hold this.",
        "**1. Conclusion**",
        "**What would prove it wrong.** Inflation below 1.5% for 3 months.",
    ],
)
def test_a_supported_line_passes(line):
    assert ap.check_brief(line, PACK) == []


@pytest.mark.parametrize(
    ("line", "number"),
    [
        ("Inflation was 2.4% (`CPI_X`).", "2.4"),
        ("Inflation was 0.9% (`CPI_X`).", "0.9"),  # in the pack, but of the other series
        ("Growth was 2.2% last year.", "2.2"),  # in the pack, but the line names no series
        ("**What would prove it wrong.** Less.\n## Evidence\nIt was 1.9%.", "1.9"),
        ("Jobs rose (`JOBS_X`).", "JOBS_X"),
        ("Inflation was 2.232% (`CPI_X`) and 5% before.", "5"),
        ("The rate rose by 2026.5 (`CPI_X`).", "2026.5"),
    ],
)
def test_an_unsupported_number_is_caught(line, number):
    assert [p.number for p in ap.check_brief(line, PACK)] == [number]
