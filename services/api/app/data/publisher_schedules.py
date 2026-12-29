"""What publishers say about their own release dates, where the usual lag gets it wrong (rule 9).

The release check dates the next value from the gap between a period and its release. For most
series loaded from a source without vintages that gap is itself an estimate, so three cases need
the publisher's word:

- `WEEKLY`: daily values that the publisher releases once a week;
- `PAUSES`: the publisher has announced that it stops for some weeks;
- `LATE_AT_SOURCE`: the publisher was asked and does not have the value yet. This explains, it does
  not excuse: the series stays overdue and unusable (rules 2 and 3), and the note ends by itself
  when a newer value arrives.

Nothing here may move a date without the publisher's own statement.
"""

from dataclasses import dataclass
from datetime import date, timedelta

FRIDAY = 4


@dataclass(frozen=True)
class WeeklyRelease:
    weekday: int
    business_days_behind: int  # the newest value is this many business days older than the release
    closed: frozenset[date]  # release days lost to holidays: the next business day instead
    source: str


@dataclass(frozen=True)
class Pause:
    last_value: date  # the last value published before the pause
    resumes: date
    source: str


@dataclass(frozen=True)
class LateNote:
    last_period: date  # what the publisher held when it was asked
    checked: date
    finding: str


# "Capital Market Yields - Government Bonds - Daily - F2": weekly, Fridays 2.00 pm, for yields up to
# two business days earlier. The table read on 18, 22, 24 and 25 Dec 2026 says "Publication date
# 18-Dec-2026", a Friday, and ends on 16 Dec.
_RBA_F2 = WeeklyRelease(
    weekday=FRIDAY,
    business_days_behind=2,
    closed=frozenset({date(2026, 12, 25), date(2026, 12, 28), date(2027, 1, 1)}),
    source="RBA, Frequency of Statistical Releases (rba.gov.au/schedules-events)",
)
WEEKLY: dict[str, WeeklyRelease] = {"RBA_YIELD_2Y": _RBA_F2, "RBA_YIELD_10Y": _RBA_F2}

# Read 25 Dec 2026: no curves over Christmas and New Year; on 4 January 2027 the Bank publishes the
# missing days with the latest ones, from the curve of 18 December on its new data providers.
PAUSES: dict[str, Pause] = {
    series_id: Pause(
        last_value=date(2026, 12, 17),
        resumes=date(2027, 1, 4),
        source="Bank of England, yield curves page (bankofengland.co.uk/statistics/yield-curves)",
    )
    for series_id in ("BOE_GLC_NOM_2Y", "BOE_GLC_NOM_10Y")
}

_CHECKED = date(2026, 12, 29)  # every note below but the OECD's and FRED's
_EARLIER = date(2026, 12, 25)
_ALBANIA_BOP = (
    "Eurostat's table, updated 18 Dec 2026, ends in August for Albania; 23 others have September"
)
LATE_AT_SOURCE: dict[str, LateNote] = {
    **{
        f"ESTAT_BOPM_{k}_AL": LateNote(date(2026, 8, 1), _CHECKED, _ALBANIA_BOP)
        for k in ("GCRE", "GDEB", "IN1BAL", "IN2BAL", "KABAL", "SBAL", "SCRE", "SDEB")
    },
    **{
        f"ESTAT_RETAIL_{c}": LateNote(
            date(2026, 9, 1),
            _CHECKED,
            f"Eurostat's table has no October value for {name}; 32 others have one",
        )
        for c, name in (("AL", "Albania"), ("EL", "Greece"))
    },
    "ESTAT_PPI_AL": LateNote(
        date(2026, 9, 1),
        _CHECKED,
        "Eurostat's table, updated 23 Dec 2026, has no October value for Albania; 34 others do",
    ),
    "ESTAT_UNE_MT": LateNote(
        date(2026, 9, 1),
        _CHECKED,
        "Eurostat's table, updated 22 Dec 2026, has no October value for Malta; 19 others have one",
    ),
    **{
        f"IMF_RES_{c}": LateNote(
            date(2026, 7, 1),
            _CHECKED,
            f"the IMF has no value after July for {name}; 44 others have September or later",
        )
        for c, name in (("BRN", "Brunei"), ("GHA", "Ghana"), ("UZB", "Uzbekistan"))
    },
    **{
        f"IMF_CPI_{c}": LateNote(
            last,
            _CHECKED,
            f"the IMF has no value after {month} for {name}; 32 others have September or later",
        )
        for c, name, last, month in (
            ("COG", "Congo", date(2026, 8, 1), "August"),
            ("NGA", "Nigeria", date(2026, 8, 1), "August"),
            ("MDA", "Moldova", date(2026, 7, 1), "July"),
        )
    },
    "OECD_BCI_AUS": LateNote(
        date(2026, 8, 1),
        _EARLIER,  # not asked again on 29 Dec: it had refused another request (rule 28)
        "the OECD has no value after August for Australia; 21 others have September or later",
    ),
    "BIS_CBPOL_IN": LateNote(
        date(2026, 9, 1),
        _CHECKED,
        "the BIS has no value after September for India; the 30 others have November",
    ),
    "TRESEGESM052N": LateNote(
        date(2026, 9, 1),
        _EARLIER,
        "FRED last updated Spain from the IMF on 16 Nov 2026, to September",
    ),
}


def _business_days_after(day: date, n: int) -> date:
    while n:
        day += timedelta(days=1)
        n -= day.weekday() < 5
    return day


def _open_day(day: date, closed: frozenset[date]) -> date:
    while day in closed or day.weekday() >= 5:
        day += timedelta(days=1)
    return day


def next_weekly(rule: WeeklyRelease, last_period: date) -> date:
    """The release after the one that brought `last_period`."""
    earliest = _business_days_after(last_period, rule.business_days_behind)
    held = earliest + timedelta(days=(rule.weekday - earliest.weekday()) % 7)
    return _open_day(held + timedelta(days=7), rule.closed)


def published_due(series_id: str, last_period: date | None) -> date | None:
    """The next release by the publisher's own statement, or None: use the usual lag."""
    if last_period is None:
        return None
    pause = PAUSES.get(series_id)
    if pause is not None and pause.last_value <= last_period < pause.resumes:
        return pause.resumes
    weekly = WEEKLY.get(series_id)
    return next_weekly(weekly, last_period) if weekly is not None else None


def late_note(series_id: str, last_period: date | None) -> str:
    """Why the publisher has nothing newer, while that is still what QuFin holds."""
    note = LATE_AT_SOURCE.get(series_id)
    if note is None or note.last_period != last_period:
        return ""
    return f"{note.finding} (checked {note.checked.isoformat()})"
