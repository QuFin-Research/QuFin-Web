"""Australia: the ABS data API and the RBA table readers, and the declared series."""

from datetime import date

import pytest

from app.connectors.abs_api import AbsApiError, parse_period, parse_series
from app.connectors.rba_csv import RbaCsvError, parse_date, parse_table
from app.data.au_ids import ABS_SERIES, RBA_SERIES
from app.data.macro_catalog import BY_ID
from app.jobs.ingest_au import release_date


def _answer(mult: str = "6", periods=("2026-Q2", "2026-Q3")):
    return {
        "data": {
            "structures": [
                {
                    "dimensions": {"observation": [{"values": [{"id": p} for p in periods]}]},
                    "attributes": {
                        "series": [
                            {"id": "UNIT_MULT", "values": [{"id": "3"}, {"id": mult}]},
                        ]
                    },
                }
            ],
            "dataSets": [
                {"series": {"0:0": {"attributes": [1], "observations": {"0": [1.5], "1": [None]}}}}
            ],
        }
    }


def test_periods_are_the_first_day_of_the_month_quarter_or_year():
    assert parse_period("2026-10") == date(2026, 10, 1)
    assert parse_period("2026-Q3") == date(2026, 7, 1)
    assert parse_period("2026") == date(2026, 1, 1)
    with pytest.raises(AbsApiError):
        parse_period("Q3-2026")


def test_an_abs_answer_gives_dated_values_and_checks_the_scale():
    assert parse_series(_answer(), 6) == [(date(2026, 4, 1), 1.5)]  # the blank cell is skipped
    with pytest.raises(AbsApiError, match="scale is millions"):
        parse_series(_answer(), 3)
    with pytest.raises(AbsApiError, match="not an SDMX"):
        parse_series({}, 6)


def test_an_rba_table_gives_the_wanted_series_with_both_date_forms():
    text = "F2 TEST\nTitle,A,B\nSeries ID,ID1,ID2\n09-Dec-2026,4.1,\n10/12/2026,4.2,7\nnote,,\n"
    got = parse_table(text, {"ID1"})
    assert got == {"ID1": [(date(2026, 12, 9), 4.1), (date(2026, 12, 10), 4.2)]}
    assert parse_date("30-Nov-2026") == date(2026, 11, 30) and parse_date("x") is None
    with pytest.raises(RbaCsvError, match="no series"):
        parse_table(text, {"NOPE"})
    with pytest.raises(RbaCsvError, match="no Series ID"):
        parse_table("a,b\n", {"ID1"})


def test_release_dates_are_late_and_never_on_a_weekend():
    assert release_date((5, 10), date(2026, 7, 1)) == date(2026, 12, 10)
    assert release_date((1, 31), date(2026, 1, 1)) == date(2026, 3, 2)  # 28 Feb is a Saturday
    assert release_date((1, 30), date(2026, 12, 1)) == date(2027, 2, 1)


def test_every_australian_series_is_in_the_catalogue_once_with_a_reason():
    ids = [s.id for s in (*ABS_SERIES, *RBA_SERIES)]
    assert len(ids) == len(set(ids)) and all(i in BY_ID for i in ids)
    assert all(s.cycle_reason and s.title and s.release_name for s in (*ABS_SERIES, *RBA_SERIES))


def test_a_series_published_in_successive_products_is_one_series_without_overlap():
    segmented = [s for s in ABS_SERIES if s.segments]
    assert {s.id for s in segmented} == {"ABS_TRIMMED_MEAN", "ABS_SERVICES_CPI"}
    for spec in segmented:
        pairs = list(zip(spec.segments, spec.segments[1:], strict=False))
        assert all(a.stop == b.start for a, b in pairs), spec.id  # each period in one product
        assert spec.unit_kind == "rate_percent" and spec.change == "diff"  # published as a change


def test_an_unreadable_rba_history_file_is_an_error_not_an_empty_series():
    from app.connectors.rba_csv import parse_history

    with pytest.raises(RbaCsvError, match="not a readable workbook"):
        parse_history(b"not a workbook", {"FIRMMBAB90D"})


def test_the_rba_history_files_continue_the_same_series():
    by_id = {s.id: s for s in RBA_SERIES}
    assert by_id["RBA_BILL_3M"].history == "f01dhist" and by_id["RBA_BILL_3M"].frequency == "Daily"
    assert {by_id["RBA_YIELD_2Y"].history, by_id["RBA_YIELD_10Y"].history} == {"f02dhist"}


def test_every_australian_proxy_has_a_reason_and_the_gap_it_covers():
    from app.data.match_quality import PROXY_FOR, match_of

    weak = {
        "ABS_MANUFACTURING_OUTPUT": "industrial_production",
        "ABS_MINING_OUTPUT": "industrial_production",
        "ABS_COMPENSATION_OF_EMPLOYEES": "personal_income",
        "ABS_REAL_UNIT_LABOUR_COSTS": "unit_labour_costs",
    }
    for series_id, gap in weak.items():
        match = match_of(series_id)
        assert match.quality == "WEAK_PROXY" and len(match.note) > 30, series_id
        assert PROXY_FOR[series_id] == ("AU", gap)
    assert match_of("ABS_MANUFACTURING_PPI").quality == "CLOSE_PROXY"
