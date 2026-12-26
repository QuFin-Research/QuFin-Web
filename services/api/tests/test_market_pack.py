"""Pair and commodity packs: worked-out figures compare like with like, and what QuFin does not hold
is said (rules 8, 16, 23)."""

from datetime import date, timedelta

import pytest

from app.data.macro_catalog import BY_ID
from app.data.market_views import COMMODITY_VIEWS
from app.data.positioning_catalog import BY_SYMBOL
from app.jobs import analyst_pack as ap
from app.jobs import market_pack as mp
from app.jobs.coverage_matrix import build
from app.jobs.gap_workbook import read_notes
from tests.test_macro_api import db_session, ingested  # noqa: F401  (shared fixtures)

DAY = date(2026, 12, 22)


def daily(first: date, count: int, value=lambda n: float(n)):
    return tuple((first + timedelta(days=n), value(n)) for n in range(count))


def test_a_range_gives_the_low_the_high_and_the_place_of_the_latest():
    points = daily(DAY - timedelta(days=2000), 2001)
    rows = mp.ranges(points, "Daily")
    assert [r[0] for r in rows] == ["1 year", "5 years", "all"]
    assert rows[0][1:4] == ("1636 (2025-12-23)", "2000 (2026-12-22)", "100%")


def test_a_window_longer_than_the_history_is_left_out():
    assert [r[0] for r in mp.ranges(daily(DAY - timedelta(days=400), 401), "Daily")] == [
        "1 year",
        "all",
    ]


def test_parts_are_combined_only_on_days_all_of_them_have():
    a, b = {date(2026, 1, 1): 2.86, date(2026, 1, 2): 2.9}, {date(2026, 1, 1): 2.16}
    assert mp.combine([(a, 1), (b, 1)]) == ((date(2026, 1, 1), 5.02),)
    assert mp.combine([(a, 1), (b, -1)]) == ((date(2026, 1, 1), 0.7),)


@pytest.mark.parametrize(
    ("month_end", "expected", "basis"),
    [
        (False, 15.0, "monthly, daily side averaged"),
        (True, 30.0, "monthly, daily side at month end"),
    ],
)
def test_daily_data_meet_monthly_data_as_the_month_does(month_end, expected, basis):
    november = daily(date(2026, 11, 1), 45)  # to 15 December: that month is not finished
    monthly = ((date(2026, 11, 1), 1.0), (date(2026, 12, 1), 2.0))
    left, right, how = mp.matched(november, "Daily", monthly, "Monthly", month_end)
    assert how == basis and len(left) == len(right) == 1
    assert left[0] == (date(2026, 11, 1), pytest.approx(expected - 0.5 if not month_end else 29.0))


def test_quarterly_data_is_not_forced_into_a_rate_gap():
    assert mp.matched(daily(DAY, 3), "Daily", daily(DAY, 3), "Quarterly") == ((), (), "")


def test_stocks_are_compared_with_the_same_week_of_each_year():
    points = tuple((date(2020, 1, 3) + timedelta(weeks=n), float(n)) for n in range(364))
    last = points[-1][0]
    found = mp.same_week(points)
    assert [d.year for d, _ in found] == [last.year - n for n in range(1, 6)]
    assert mp.same_week(points[-60:]) == found[:1]


def test_every_name_in_the_views_exists(db_session):  # noqa: F811
    cells = {(c.concept_key, c.iso3) for c in build(db_session, DAY)}
    gaps = {n.subject for n in read_notes() if n.list == "commodities"}
    for view in COMMODITY_VIEWS.values():
        ids = {view.price, *view.others, *view.balance, *view.seasonal, *sum(view.spreads, ())}
        assert ids <= set(BY_ID), view.code
        assert set(view.drivers) <= cells and set(view.gaps) <= gaps, view.code
        assert not view.positions or view.positions in BY_SYMBOL, view.code


def test_every_world_bank_price_is_in_a_pack():
    shown = {i for v in COMMODITY_VIEWS.values() for i in (v.price, *v.others)}
    assert {i for i in BY_ID if i.startswith("WB_PRICE_")} <= shown


def test_every_pair_has_an_economy_on_both_sides():
    assert len(mp.PAIRS) == 19 and mp.find_pair("usd/jpy").code == "USDJPY"
    assert mp.economy("EUR") == "EMU" and mp.economy("USD") == "USA"
    assert all(len(mp.economy(c)) == 3 for p in mp.PAIRS.values() for c in (p.base, p.quote))


@pytest.mark.parametrize("find", [mp.find_pair, mp.find_commodity])
def test_what_qufin_does_not_have_is_refused(find):
    with pytest.raises(ValueError, match="EURTRY"):
        find("EURTRY")


def test_an_empty_database_gives_a_pack_that_says_so(db_session, ingested):  # noqa: F811
    text = mp.pair_pack(db_session, mp.find_pair("USDJPY"), DAY)
    assert "No gap can be worked out for: Policy rate, 3-month yield" in text
    assert "- JPY: Policy rate" in text and f"{ap.NOT_HELD}." in text
    text = mp.commodity_pack(db_session, mp.find_commodity("copper"), DAY)
    assert "- Supply, demand and stocks of copper" in text


def test_the_checker_reads_positions_and_gaps_of_a_pack():
    pack = (
        "| Net position | `CFTC_097741` | -18220 | contracts |\n"
        "| 2-year yield | `DGS2` and `MOF_JGB_2Y` | 4.85 | 1.872 | 2.978 (2026-12-22) | daily |\n"
    )
    good = "Funds were short 18,220 contracts (`CFTC_097741`). The gap is 2.98 points (`DGS2`)."
    assert ap.check_brief(good, pack) == []
    assert [p.number for p in ap.check_brief("The gap is 3.1 points (`DGS2`).", pack)] == ["3.1"]
