"""Statistics Canada connector and series declarations (no network)."""

from datetime import date

import pytest

from app.connectors.statcan import StatcanError, parse_points
from app.data.indicator_concepts import SERIES_CONCEPTS
from app.data.statcan_ids import EARLIER, STATCAN_BY_ID, STATCAN_SERIES
from app.domain.joins import still_fits
from app.jobs.ingest_statcan import release_date, statcan_observations


def _body(*points, status="SUCCESS"):
    return [{"status": status, "object": {"vectorDataPoint": list(points)}}]


def _p(period, value, scalar=3):
    return {"refPer": period, "value": value, "scalarFactorCode": scalar}


def test_points_are_dated_numbers_oldest_first_and_blank_cells_are_skipped():
    body = _body(_p("2026-02-01", 2.5), _p("2026-01-01", 1.5), _p("2026-03-01", None))
    assert parse_points(body, 3) == [(date(2026, 1, 1), 1.5), (date(2026, 2, 1), 2.5)]


def test_a_rescaled_table_is_an_error_not_a_silent_change_of_units():
    with pytest.raises(StatcanError, match="scale"):
        parse_points(_body(_p("2026-01-01", 1.0, scalar=6)), 3)


def test_a_failed_or_empty_answer_is_an_error():
    with pytest.raises(StatcanError):
        parse_points(_body(status="FAILED"), 3)
    with pytest.raises(StatcanError, match="no values"):
        parse_points(_body(_p("2026-01-01", None)), 3)


def test_release_dates_are_clamped_to_the_month_and_rolled_off_weekends():
    ip = next(s for s in STATCAN_SERIES if s.id == "STATCAN_IP")  # two months on, the 30th
    assert release_date(ip, date(1998, 1, 1)) == date(1998, 3, 30)
    assert release_date(ip, date(1997, 12, 1)) == date(
        1998, 3, 2
    )  # no 30th of February: the 28th, a Saturday
    assert release_date(ip, date(2026, 9, 1)) == date(2026, 11, 30)
    employment = next(s for s in STATCAN_SERIES if s.id == "STATCAN_EMPLOYMENT")
    assert release_date(employment, date(2026, 11, 1)) == date(2026, 12, 14)  # a Monday


def test_every_series_has_a_concept_and_one_series_per_concept():
    concepts = [SERIES_CONCEPTS[("CA", s.id)] for s in STATCAN_SERIES]
    assert len(concepts) == len(set(concepts)) == len(STATCAN_SERIES)


def test_the_batches_are_declared_once_per_concept_and_scale():
    ids = {s.id for s in STATCAN_SERIES}
    assert {"STATCAN_CORE_CPI", "STATCAN_RETAIL_VOLUME", "STATCAN_BUILDING_PERMITS"} <= ids
    assert len(ids) == len(STATCAN_SERIES) == 40


def test_an_older_table_must_still_fit_by_its_factor():
    table = [(date(1997, m, 1), 100.0) for m in range(1, 13)] + [(date(2005, 1, 1), 100.0)]
    now = [(date(1997, m, 1), 100.3) for m in range(1, 13)]
    assert still_fits(table, [*now, (date(2005, 1, 1), 104.4)])  # later years may drift
    assert not still_fits(table, [(p, v * 1.1) for p, v in now])  # a new base year
    assert not still_fits(table, [(date(2020, 1, 1), 100.0)])  # nothing to compare


class Tables:
    """Statistics Canada's vectors, by number."""

    def __init__(self, **vectors):
        self.vectors, self.asked = vectors, []

    def vector(self, vector, _scalar, start):
        self.asked.append(vector)
        return [(date(y, 1, 1), v) for y, v in self.vectors[f"v{vector}"] if y >= start.year]


def test_canadas_older_trade_balance_is_exports_less_imports():
    spec = STATCAN_BY_ID["STATCAN_TRADE_BALANCE"]
    [older] = EARLIER[spec.id]
    client = Tables(
        **{
            f"v{spec.vector}": [(1997, 3000.0)],
            f"v{older.vector}": [(1995, 20000.0), (1996, 21000.0), (1997, 25000.0)],
            f"v{older.minus}": [(1996, 19000.0), (1997, 22000.0)],
        }
    )
    got = {p.year: v for p, v in statcan_observations(client, spec, date(1990, 1, 1))}
    assert got == {1996: pytest.approx(2000.0 * older.factor), 1997: 3000.0}  # 1995 lacks imports


def test_older_tables_continue_a_series_backwards_and_never_replace_its_values():
    spec = STATCAN_BY_ID["STATCAN_RETAIL_VOLUME"]
    first, second = EARLIER[spec.id]
    client = Tables(
        **{
            f"v{spec.vector}": [(2017, 200.0), (2018, 210.0)],
            f"v{first.vector}": [(2004, 100.0), (2017, 200.0 / first.factor)],
            f"v{second.vector}": [(1992, 50.0), (2004, 100.0 * first.factor / second.factor)],
        }
    )
    got = {p.year: v for p, v in statcan_observations(client, spec, date(1990, 1, 1))}
    assert got[2017] == 200.0 and got[2018] == 210.0
    assert got[2004] == pytest.approx(100.0 * first.factor)
    assert got[1992] == pytest.approx(50.0 * second.factor)
    client.asked.clear()
    statcan_observations(client, spec, date(2018, 1, 1))
    assert client.asked == [spec.vector]  # a short refresh does not ask for the older tables
    client.vectors[f"v{spec.vector}"] = [(2017, 260.0)]
    with pytest.raises(StatcanError, match="no longer fits"):
        statcan_observations(client, spec, date(1990, 1, 1))
