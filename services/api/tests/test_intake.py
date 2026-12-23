"""Rule 45: the intake gate."""

from dataclasses import replace
from datetime import date

from app.data.macro_catalog import CATALOG
from app.domain.intake import (
    IntakeRecord,
    legacy_intact,
    load_legacy,
    load_records,
    missing_periods,
    record_problems,
)
from app.jobs import intake_check
from app.jobs.probe import summarise

DAY = date(2026, 12, 23)
_OK = IntakeRecord(
    series_id="X",
    date_checked="2026-12-23",
    offered_first="2007-01-01",
    offered_first_in_scope="2007-01-01",
    offered_last="2026-11-01",
    frequency="Monthly",
    held_first="2007-01-01",
    held_last="2026-11-01",
    missing_periods="0",
    missing_reason="",
    older_search="table one => starts in 2007 | table two => starts in 2007 | "
    "old site => no file found",
    late_reason="table note: starts in 2007",
    latest_check="held equals latest",
    terms="https://example.org/terms; 2026-12-23; open",
    one_source="none other",
    breaks="none found",
)


def test_a_complete_record_has_no_problems():
    assert record_problems(_OK, True, DAY) == []


def test_every_catalog_series_is_legacy_or_has_a_record():
    legacy, records = load_legacy(), load_records()
    assert legacy_intact(), "the exempt list is closed (rule 45)"
    for s in CATALOG:
        assert s.id in legacy or s.id in records, s.id


def test_the_repository_records_pass_rule_45():
    assert intake_check.static_problems() == []


def test_a_truncated_backfill_fails():
    rec = replace(_OK, held_first="2010-01-01")
    assert any("truncated" in p for p in record_problems(rec, True, DAY))


def test_a_series_that_stopped_before_the_source_fails():
    rec = replace(_OK, held_last="2026-05-01")
    assert any("earlier than the source offers" in p for p in record_problems(rec, True, DAY))


def test_missing_periods_need_a_reason_found_at_the_source():
    rec = replace(_OK, missing_periods="24", missing_reason="")
    assert any("no reason" in p for p in record_problems(rec, True, DAY))
    rec = replace(_OK, missing_periods="24", missing_reason="UNEXPLAINED")
    assert any("no reason" in p for p in record_problems(rec, True, DAY))
    rec = replace(_OK, missing_periods="24", missing_reason="quarterly before 1993")
    assert not any("no reason" in p for p in record_problems(rec, True, DAY))


def test_a_late_start_needs_three_searches_or_open_and_a_note():
    short = replace(_OK, older_search="table one => starts in 2007 | table two => starts in 2007")
    assert any("needs 3 searches" in p for p in record_problems(short, True, DAY))
    assert record_problems(replace(_OK, older_search="OPEN: older file not found"), True, DAY) == []
    assert any("HISTORY_NOTES" in p for p in record_problems(_OK, False, DAY))
    assert any("no reason" in p for p in record_problems(replace(_OK, late_reason=""), True, DAY))


def test_a_start_by_1990_needs_no_search():
    early = replace(_OK, offered_first="1985-03-01", older_search="", late_reason="")
    assert record_problems(early, False, DAY) == []


def test_terms_must_name_address_date_and_class():
    assert any("terms" in p for p in record_problems(replace(_OK, terms="unknown"), True, DAY))
    bad = replace(_OK, terms="https://x; 2026-12-23; free")
    assert any("terms" in p for p in record_problems(bad, True, DAY))


def test_a_new_series_without_a_record_fails():
    one = next(s.id for s in CATALOG if s.id not in load_legacy())
    problems = intake_check.static_problems(records={}, legacy=load_legacy())
    assert any(p.series_id == one and "no intake record" in p.detail for p in problems)


def test_a_declaration_typed_differently_from_the_probe_fails():
    records = load_records()
    rec = records["HKMA_HIBOR_3M"]
    wrong = {
        **records,
        "HKMA_HIBOR_3M": replace(rec, offered_last="2026-10-01", held_last="2026-10-01"),
    }
    problems = intake_check.static_problems(records=wrong)
    assert any("declaration" in p.detail for p in problems)


def test_missing_periods_counts_gaps_for_monthly_and_quarterly_series():
    months = [date(2020, 1, 1), date(2020, 2, 1), date(2020, 5, 1)]
    assert missing_periods(months, "Monthly") == [date(2020, 3, 1), date(2020, 4, 1)]
    quarters = [date(2020, 1, 1), date(2020, 10, 1)]
    assert missing_periods(quarters, "Quarterly") == [date(2020, 4, 1), date(2020, 7, 1)]
    assert missing_periods(months[:1], "Monthly") == []


def test_the_probe_summary_starts_the_scope_at_1990_and_counts_holes_from_there():
    obs = [(date(1989, 3, 1), 1.0), (date(1990, 3, 1), 2.0), (date(1990, 6, 1), 3.0)]
    got = summarise(obs, "Monthly")
    assert (got.first, got.first_in_scope, got.last) == (
        date(1989, 3, 1),
        date(1990, 3, 1),
        date(1990, 6, 1),
    )
    assert got.missing == [date(1990, 4, 1), date(1990, 5, 1)]
