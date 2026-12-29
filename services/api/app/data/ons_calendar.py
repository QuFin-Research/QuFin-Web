"""When each ONS period became public, for series the ONS publishes without vintages.

The ONS time series carry no release dates per period, so each is dated by a rule that errs late
(rule 9), read from the usual pattern of the ONS release calendar (checked 13 Nov 2026):

- labour market (unemployment rate, a rolling three-month window dated by its last month):
  published in the middle of the second month after (July in mid-September); dated the last
  weekday of that month;
- consumer price inflation (monthly): published in the third week of the next month; dated the
  last weekday of the next month;
- quarterly national accounts (GDP): the first estimate follows within about six weeks and the
  full quarterly accounts about three months after the quarter ends; a quarter starting on
  1 April is dated 30 September (the last weekday of the sixth month from its start).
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


def labour_market_release(period: date) -> date:
    return _last_weekday_before(_first_of(period.year, period.month + 3))


def inflation_release(period: date) -> date:
    return _last_weekday_before(_first_of(period.year, period.month + 2))


def trade_release(period: date) -> date:
    """Trade in goods follows about six weeks after the month (September data on 12 November):
    dated the last weekday of the third month from its start."""
    return _last_weekday_before(_first_of(period.year, period.month + 3))


def national_accounts_release(period: date) -> date:
    return _last_weekday_before(_first_of(period.year, period.month + 6))


def productivity_release(period: date) -> date:
    """Unit labour costs: 2026 Q2 came out on 17 Nov 2026 and Q3 is due on 4 Mar 2027, so the
    end of the ninth month from the quarter's start (rule 9, err late)."""
    return _last_weekday_before(_first_of(period.year, period.month + 9))


RELEASES: dict[str, dict[str, Callable[[date], date]]] = {
    "Monthly": {
        "MGSX": labour_market_release,
        "DKO8": inflation_release,
        "D7F5": inflation_release,
        "BOKI": trade_release,
        "BQKQ": trade_release,
        "BQKO": trade_release,
        "IKBJ": trade_release,
        # Production comes with monthly GDP, six weeks after the month (October on 11 Dec);
        # retail sales about three and a half weeks after (November due on 18 Dec).
        "K222": trade_release,
        "J5EK": inflation_release,
        "MGRZ": labour_market_release,
        "AP2Y": labour_market_release,
        # Producer prices come out with consumer prices, in the third week (November on 16 Dec).
        "GB7S": inflation_release,
        "YBWI": labour_market_release,
        # Public finances and retail sales come out in the third week of the next month.
        "NMFX": inflation_release,
        "J5C4": inflation_release,
    },
    # The investment position follows the quarter by about twelve weeks (Q2 in late September,
    # Q3 due 22 December): the same late date as the quarterly accounts.
    "Quarterly": {
        "ABMI": national_accounts_release,
        "ABJR": national_accounts_release,
        "LNNL": productivity_release,
        "FZLT": productivity_release,
        "CAER": national_accounts_release,
        "NRJR": national_accounts_release,
        "HBQC": national_accounts_release,
        "HBQA": national_accounts_release,
        "HBQB": national_accounts_release,
    },
}


def release_for(frequency: str, cdid: str) -> Callable[[date], date]:
    return RELEASES[frequency][cdid]
