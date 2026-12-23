"""Rules 41 to 43: the coverage contract, the break register and the remediation records."""

from datetime import date

from sqlalchemy import select

from app.data.contract_records import BREAKS, REMEDIATIONS, expected_break_series
from app.domain import contract
from app.stores.contract import RemediationRow
from app.stores.macro import MacroSeriesRow, MacroStore, SeriesMeta
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

META = SeriesMeta(
    id="TEST_CONTRACT",
    source="bls",
    title="Test",
    units="Index",
    frequency="Monthly",
    seasonal_adjustment="Not Seasonally Adjusted",
    country="US",
    dimension="external",
    last_updated=None,
    cycle=None,
    source_name="Test publisher",
    release_name="Test release",
)

LOG = (
    "## Appendix C. Change log\n\n| Date | Rules | Change | Reason | Approver |\n"
    "|---|---|---|---|---|\n"
    "| 1 Jan 2027 | 41 | {change} | r | Owner |\n\n## Appendix D. Transitional\n\n"
    "| 41 | `Population complete: coverage declarations` | meaning |\n"
)


def _load(db_session, first=date(1990, 1, 1), last=date(2026, 10, 1)):  # noqa: F811
    store = MacroStore(db_session)
    store.record_latest(META, [(first, 1.0), (last, 2.0)], lambda p: date(2026, 11, 12), last)
    return db_session.get(MacroSeriesRow, "TEST_CONTRACT")


def test_a_phase_two_phrase_counts_only_in_the_change_log(tmp_path):
    book = tmp_path / "RULEBOOK.md"
    book.write_text(LOG.format(change="v3.16"), encoding="utf-8")
    assert not contract.enforced("41", book)  # the phrase in Appendix D is not a switch
    book.write_text(
        LOG.format(change="Population complete: coverage declarations (3 of 3, abc123)"),
        encoding="utf-8",
    )
    assert contract.enforced("41", book)
    assert not contract.enforced("42", book)


def test_the_real_rule_book_is_in_phase_one_until_the_owner_records_completion():
    assert not any(contract.enforced(rule) for rule in contract.PHRASES)


def test_a_series_without_a_declaration_is_a_defect(db_session):  # noqa: F811
    _load(db_session)
    found = [d for d in contract.coverage_defects(db_session) if d.series_id == "TEST_CONTRACT"]
    assert [d.detail for d in found] == ["no coverage declaration"]


def test_the_contract_fails_for_a_truncated_or_behind_history(db_session):  # noqa: F811
    row = _load(db_session, first=date(1995, 1, 1))
    row.declared_first, row.declared_last = date(1991, 1, 1), date(2026, 11, 1)
    row.declared_frequency, row.declaration_date = "Monthly", date(2026, 12, 19)
    row.declaration_ref = "docs/assumptions-register.md"
    db_session.commit()
    details = [d.detail for d in contract.coverage_defects(db_session)]
    assert any(x.startswith("stored from 1995-01-01") for x in details)
    assert any(x.startswith("stored to 2026-10-01") for x in details)


def test_a_complete_declaration_passes(db_session):  # noqa: F811
    row = _load(db_session)
    row.declared_first, row.declared_last = date(1985, 1, 1), date(2026, 10, 1)
    row.declared_frequency, row.declaration_date = "Monthly", date(2026, 12, 19)
    row.declaration_ref = "docs/assumptions-register.md"
    db_session.commit()
    assert [
        d for d in contract.coverage_defects(db_session) if d.series_id == "TEST_CONTRACT"
    ] == []


def test_every_series_the_code_joins_from_several_tables_has_a_registered_break():
    registered = {b.series_id for b in BREAKS}
    assert set(expected_break_series()) <= registered


def test_every_break_states_its_source_and_the_difference():
    assert all(b.source and b.difference and b.kind for b in BREAKS)


def test_a_remediation_is_recorded_with_the_catalog_version_before_and_after(db_session):  # noqa: F811
    counts = contract.register(db_session, "abc123")
    assert counts["remediations"] == sum(len(r.series) for r in REMEDIATIONS)
    rows = list(db_session.scalars(select(RemediationRow)))
    assert rows and all(
        r.catalog_version_before == r.catalog_version_after == "abc123" for r in rows
    )
    assert contract.remediation_defects(db_session) == []


def test_construction_history_file_is_read_newest_first_with_preliminary_marks():
    import io

    import openpyxl

    from app.connectors.census import parse_construction_file

    book = openpyxl.Workbook()
    sheet = book.active
    sheet.append(["Value of Construction Put in Place"])
    sheet.append(["(Millions of dollars)"])
    sheet.append([])
    sheet.append(["Date", "Total", "Residential"])
    sheet.append(["Oct-26p", "300", "100"])
    sheet.append(["Sep-26r", "290", "90"])
    sheet.append(["Jan-93", "10", "4"])
    buffer = io.BytesIO()
    book.save(buffer)
    assert parse_construction_file(buffer.getvalue(), 2) == [
        (date(1993, 1, 1), 4.0),
        (date(2026, 9, 1), 90.0),
        (date(2026, 10, 1), 100.0),
    ]


def test_fso_csv_reads_months_and_quarters_and_skips_missing_values():
    from app.connectors.fso import parse_csv

    content = (
        b"DATAFLOW,NOGA,TIME_PERIOD,OBS_VALUE,OBS_STATUS\n"
        b"x,47,2026-Q3,5.5,A\n"
        b"x,47,2026-Q2,,L\n"
        b"x,47,2026-10,100.25,P\n"
    )
    assert parse_csv(content) == [
        (date(2026, 7, 1), 5.5),
        (date(2026, 10, 1), 100.25),
    ]


def test_snb_csv_picks_rows_by_code_and_skips_empty_values():
    from datetime import date

    from app.connectors.snb import parse_csv

    body = (
        '\ufeff"CubeId";"zimoma"\n"PublishingDate";"2026-12-01 14:30"\n\n"Date";"D0";"Value"\n'
        '"1992-01";"EG3M";"7.264"\n"1992-02";"EG3M";\n"1992-03";"SARON";"1.0"\n'
        '"1992-04";"EG3M";"7.1"\n'
    ).encode()
    assert parse_csv(body, ("EG3M",)) == [(date(1992, 1, 1), 7.264), (date(1992, 4, 1), 7.1)]
    quarterly = b'"Date";"D0";"D1";"Value"\n"2026-Q3";"L0";"S";"-5.5"\n'
    assert parse_csv(quarterly, ("L0", "S")) == [(date(2026, 7, 1), -5.5)]


def test_censtatd_table_picks_rows_dates_quarters_and_skips_empty_figures():
    from datetime import date

    from app.connectors.censtatd import parse_table

    body = {
        "header": {"status": {"name": "Success"}},
        "dataSet": [
            {"freq": "Q", "period": "202609", "sv": "CON", "svDesc": "HK$ million", "figure": 5},
            {"freq": "Q", "period": "202606", "sv": "CON", "svDesc": "HK$ million", "figure": ""},
            {"freq": "Q", "period": "202603", "sv": "CON", "svDesc": "Index", "figure": 9},
            {"freq": "Y", "period": "2025", "sv": "CON", "svDesc": "HK$ million", "figure": 7},
        ],
    }
    assert parse_table(body, "Q", "CON", "HK$ million", {}) == [(date(2026, 7, 1), 5.0)]


def test_hkma_records_are_dated_by_month_and_null_is_skipped():
    from datetime import date

    from app.connectors.hkma import parse_records

    body = {
        "header": {"success": True},
        "result": {
            "records": [
                {"end_of_month": "2026-10", "ir_3m": 3.2},
                {"end_of_month": "2026-11", "ir_3m": None},
            ]
        },
    }
    assert parse_records(body, "ir_3m") == [(date(2026, 10, 1), 3.2)]
