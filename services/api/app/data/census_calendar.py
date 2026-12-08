"""When each Census period became public, for series the Census API serves without vintages.

The API carries current values only, so each period is dated by a rule that errs late (rule 9),
read from the usual position of the Census release schedule (calendar read 9 Dec 2026): advance
retail sales in mid-month after, durable goods in the last week of the month after, new home sales
in the last week of the month after, factory orders on about the fourth working day of the second
month, construction spending on the first working day of the second month, wholesale and business
inventories and sales mid second month, the housing vacancy survey in the last week of the month
after the quarter. Each is dated a few days after its usual day. The calendar shows the Census
Bureau's own dates (`published_release_dates`) where it has them.
"""

from collections.abc import Callable
from datetime import date, timedelta


def _month(period: date, months: int) -> date:
    index = period.year * 12 + period.month - 1 + months
    return date(index // 12, index % 12 + 1, 1)


def _weekday_on_or_before(day: date) -> date:
    while day.weekday() > 4:
        day -= timedelta(days=1)
    return day


def _on(period: date, months: int, day: int) -> date:
    return _weekday_on_or_before(_month(period, months) + timedelta(days=day - 1))


def retail(period: date) -> date:
    return _on(period, 1, 20)


def durable_goods(period: date) -> date:
    return _on(period, 1, 30)


def new_sales(period: date) -> date:
    return _on(period, 1, 28)


def factory(period: date) -> date:
    return _on(period, 2, 10)


def construction(period: date) -> date:
    return _on(period, 2, 5)


def wholesale(period: date) -> date:
    return _on(period, 2, 15)


def inventories(period: date) -> date:
    return _on(period, 2, 20)


def vacancies(period: date) -> date:
    """A quarter starting 1 July is dated 31 October at the latest."""
    return _weekday_on_or_before(_month(period, 4) - timedelta(days=1))


RELEASES: dict[str, Callable[[date], date]] = {
    "marts": retail,
    "advm3": durable_goods,
    "ressales": new_sales,
    "m3": factory,
    "vip": construction,
    "mwts": wholesale,
    "mtis": inventories,
    "hv": vacancies,
}
