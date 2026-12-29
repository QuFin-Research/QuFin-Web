"""When each Eurostat month became public, for series Eurostat serves without vintages.

Eurostat's release calendar (checked 13 Nov 2026) puts industrial production about six weeks
after the month (September data on 13 November) and the final HICP in the middle of the next
month. The API serves no release dates per period, so each is dated by a rule that errs late
(rule 9):

- industrial production (`sts_inpr_m`): the last weekday of the second month after the month;
- HICP (`prc_hicp_minr`): the last weekday of the month after. Eurostat publishes the final HICP
  15 to 18 days after the month and early figures (flag `e`) before that; a period first read
  earlier than this date is dated by that first read (`record_latest`, rule 9), and the final
  figure arrives as a revision, so the flash and the final are kept as separate vintages.
"""

from collections.abc import Callable
from datetime import date, timedelta


def _last_weekday_before(first_of_next_month: date) -> date:
    day = first_of_next_month - timedelta(days=1)
    while day.weekday() > 4:
        day -= timedelta(days=1)
    return day


def _first_of(year: int, month: int) -> date:
    year += (month - 1) // 12
    return date(year, (month - 1) % 12 + 1, 1)


def production_release(period: date) -> date:
    return _last_weekday_before(_first_of(period.year, period.month + 3))


def hicp_release(period: date) -> date:
    return _last_weekday_before(_first_of(period.year, period.month + 2))


def quarterly_release(period: date) -> date:
    """A quarter (dated at its first month): the last weekday of the third month after it.
    GDP is out about 65 days after the quarter and the balance of payments about 85."""
    return _last_weekday_before(_first_of(period.year, period.month + 6))


def hpi_release(period: date) -> date:
    """Date HPI conservatively on the 15th of the fourth month after the quarter."""
    return _first_of(period.year, period.month + 6) + timedelta(days=14)


def government_release(period: date) -> date:
    """Government finance and debt: out about 113 days after the quarter (Eurostat's metadata, read
    26 Dec 2026), so the last weekday of the fourth month after it."""
    return _last_weekday_before(_first_of(period.year, period.month + 7))


def survey_release(period: date) -> date:
    """The European Commission publishes its surveys at the end of the month they describe: the
    last weekday of that month. Dating each month by it is never early (rule 9)."""
    return _last_weekday_before(_first_of(period.year, period.month + 1))


RELEASES: dict[str, Callable[[date], date]] = {
    "ei_bssi_m_r2": survey_release,
    "irt_lt_mcby_m": hicp_release,  # bond yields: about two weeks after the month
    "namq_10_pe": quarterly_release,  # employment: about 70 days after the quarter
    "sts_trtu_m": hicp_release,  # retail trade: about five weeks after the month
    "sts_inppd_m": hicp_release,  # the same release, domestic market
    "sts_inpp_m": hicp_release,  # producer prices: about five weeks after the month
    "namq_10_gdp": quarterly_release,
    "ei_bpm6ca_q": quarterly_release,
    "bop_c6_q": quarterly_release,  # balance of payments: about 85 days after the quarter
    "bop_iip6_q": quarterly_release,
    "bop_c6_m": production_release,  # monthly balance of payments: about 50 days after the month
    "lc_lci_r2_q": quarterly_release,  # labour cost index: about 75 days after the quarter
    "prc_hpi_q": hpi_release,
    "gov_10q_ggnfa": government_release,
    "gov_10q_ggdebt": government_release,
    "ei_eteu27_2020_m": production_release,  # trade is out about six weeks after the month
    "sts_inpr_m": production_release,
    "prc_hicp_minr": hicp_release,
    "une_rt_m": hicp_release,  # unemployment follows the month by about four weeks
}


def permits_release(period: date) -> date:
    """Building permits are slow: on 23 Dec 2026 the euro area ended in August, so the last
    weekday of the fourth month after (rule 9, err late)."""
    return _last_weekday_before(_first_of(period.year, period.month + 5))


def wholesale_release(period: date) -> date:
    """Wholesale turnover ended in September on 23 Dec 2026, a month behind retail."""
    return _last_weekday_before(_first_of(period.year, period.month + 4))


RELEASES |= {
    "sts_cobp_m": permits_release,
    "sts_cobp_q": quarterly_release,  # quarterly permits: out within three months
    "jvs_q_r21": quarterly_release,  # vacancies: about 75 days after the quarter
    "namq_10_lp_ulc": quarterly_release,  # productivity: with the national accounts
}


def sector_accounts_release(period: date) -> date:
    """Quarterly sector accounts: about four months after the quarter (2026 Q2 was the latest on
    29 Dec 2026), so the last weekday of the fourth month after it."""
    return _last_weekday_before(_first_of(period.year, period.month + 7))


RELEASES |= {
    "nasq_10_nf_tr": sector_accounts_release,
    "une_ltu_q": quarterly_release,  # labour force survey: about 80 days after the quarter
}
# A series that comes out later than the rest of its dataset.
SERIES_RELEASES = dict.fromkeys(
    (
        "ESTAT_EA_WHOLESALE",
        "ESTAT_WHOLESALE_NO",
        "ESTAT_WHOLESALE_DK",
        "ESTAT_MOTOR_TRADE_NO",
        "ESTAT_MOTOR_TRADE_DK",
    ),
    wholesale_release,
)


def release_of(dataset: str, series_id: str = "") -> Callable[[date], date]:
    return SERIES_RELEASES.get(series_id) or RELEASES[dataset]
