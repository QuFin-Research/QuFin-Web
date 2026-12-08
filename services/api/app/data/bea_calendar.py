"""When each BEA international accounts quarter became public, for series without vintages.

The Data API carries current values only, so each quarter is dated by a rule that errs late
(rule 9): BEA publishes the first estimate of a quarter about eighty-five days after it ends
(second quarter 2026 on 24 September, third quarter on 18 December). A quarter starting on
1 April is dated 30 September, the last weekday of the sixth month from its start. The calendar
shows BEA's own dates (`published_release_dates`) where it has them.
"""

from datetime import date, timedelta


def quarterly_release(period: date) -> date:
    month = period.month + 6
    first = date(period.year + (month - 1) // 12, (month - 1) % 12 + 1, 1)
    day = first - timedelta(days=1)
    while day.weekday() > 4:
        day -= timedelta(days=1)
    return day
