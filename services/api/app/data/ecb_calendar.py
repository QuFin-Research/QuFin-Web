"""When each euro area series became public. Derived from the publishers' stated practice
(rule 9), erring late; checked 6 Nov 2026.

- Deposit facility rate: decided at monetary policy meetings and announced before it takes
  effect, so each day's rate is dated that day.
- HICP (Eurostat): a flash estimate around the end of the reference month, the final figure
  around the 17th-19th of the next month. History is dated at the final release (the 20th, or
  the next business day); the newest flash value is stored from the day it is seen and its
  final figure recorded as a revision.
- M3 (ECB monetary developments): published around the 28th of the following month; dated the
  last business day of that month.
"""

from datetime import date, timedelta


def _next_month(period: date) -> date:
    return date(period.year + period.month // 12, period.month % 12 + 1, 1)


def _weekday_on_or_after(day: date) -> date:
    while day.weekday() > 4:
        day += timedelta(days=1)
    return day


def policy_rate_release(day: date) -> date:
    return day


def reserves_release(period: date) -> date:
    """The Eurosystem publishes a month's reserves in the first week or so of the next month
    (the November position on 7 December); dated the 10th of the next month or the next
    business day, erring late."""
    return _weekday_on_or_after(_next_month(period).replace(day=10))


def bop_release(period: date) -> date:
    """Euro area balance of payments: a month is published about seven weeks later (September on
    19 November, October on 18 December); dated the 20th of the second month after, or the next
    business day. A quarter's position follows in the same way from its last month."""
    month = _next_month(_next_month(period))
    return _weekday_on_or_after(month.replace(day=20))


def bop_stock_release(period: date) -> date:
    """The international investment position of a quarter (dated by its first month) comes with
    the balance of payments of the quarter's last month: the 22nd, three months after it."""
    month = date(period.year, period.month + 2, 1)  # the quarter's last month
    for _ in range(3):
        month = _next_month(month)
    return _weekday_on_or_after(month.replace(day=22))


def daily_release(day: date) -> date:
    """A daily ECB series (the yield curve, CISS) is published the next business day."""
    return _weekday_on_or_after(day + timedelta(days=1))


def hicp_release(period: date) -> date:
    return _weekday_on_or_after(_next_month(period).replace(day=20))


def property_release(period: date) -> date:
    """The commercial property indicator is slow: on 29 Dec 2026 it ended in 2025 Q4. A quarter is
    dated at the end of the twelfth month after it ends, so never early (rule 9); an assumption."""
    day = date(period.year + 1 + (period.month + 2) // 12, (period.month + 2) % 12 + 1, 1)
    day -= timedelta(days=1)
    while day.weekday() > 4:
        day -= timedelta(days=1)
    return day


def m3_release(period: date) -> date:
    day = _next_month(_next_month(period)) - timedelta(days=1)
    while day.weekday() > 4:
        day -= timedelta(days=1)
    return day
