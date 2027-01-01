"""The hour of day each publisher releases a series, from the publisher's own calendar (rule 9).

Dates come from the derived calendars (`*_calendar.py`) and from the series' usual lag; this adds
the hour, in the publisher's own time zone, so the moment can be stored once in UTC and shown in
any user's zone. Only hours read from the publisher's published schedule are recorded here (rule
12); a series without a rule keeps a date and no hour, and is asked on the back-off tiers of the
refresh as before.

- EIA Weekly Petroleum Status Report: Wednesday 10:30 ET; every exception in the schedule table
  (https://www.eia.gov/petroleum/supply/weekly/schedule.php, read 4 Dec 2026, 13 rows to January
  2028) is a Thursday at 12:00 ET.
- Treasury Fiscal Data monthly datasets: 3 pm ET on the fourth business day of the next month
  (the release calendar of api.fiscaldata.treasury.gov, checked 5 Nov 2026).

The BLS publishes its calendar as an iCal file but refuses automated requests to it, so BLS
hours are not fetched (rule 28).
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.data.ar_ids import AR_BY_ID, indec_release
from app.data.banxico_ids import BANXICO_BY_ID
from app.data.boj_ids import BOJ_BY_ID, boj_release
from app.data.commodity_calendar import (
    gas_storage_hour,
    gas_storage_release,
    pink_sheet_release,
    steo_release,
)
from app.data.commodity_ids import ENERGY_BY_ID, GAS_STORAGE, PRICE_BY_ID
from app.data.eia_calendar import wpsr_release_date
from app.data.inegi_ids import INEGI_BY_ID
from app.data.release_clocks import clock_for
from app.data.treasury_calendar import monthly_release
from app.data.wto_calendar import tariff_release, volume_release
from app.data.wto_ids import WTO_BY_ID

NEW_YORK = "America/New_York"
# What the calendar says beside a day that no publisher gave (rules 9 and 12).
ESTIMATED = "Estimated from the usual lag; the publisher's date is not known"
EIA_SOURCE = "EIA Weekly Petroleum Status Report schedule"
TREASURY_SOURCE = "Treasury Fiscal Data release calendar"
TREASURY_MONTHLY = frozenset({"TREAS_AVG_RATE_MARKETABLE", "TREAS_INTEREST_EXPENSE"})
THURSDAY = 3


@dataclass(frozen=True)
class ReleaseTime:
    at: datetime  # UTC
    zone: str  # the publisher's own IANA zone
    source: str


GAS_SOURCE = "EIA Weekly Natural Gas Storage Report schedule"
STEO_SOURCE = "EIA Short-Term Energy Outlook schedule, 12:00"


def _at(day: date, hour: int, minute: int, zone: str) -> datetime:
    return datetime.combine(day, time(hour, minute), ZoneInfo(zone)).astimezone(UTC)


def release_day(series_id: str, source: str, period: date) -> date | None:
    """The day a period is published, from the publisher's own rule (None: use the usual lag)."""
    if series_id in ENERGY_BY_ID:
        weekly = ENERGY_BY_ID[series_id].release == GAS_STORAGE
        return gas_storage_release(period) if weekly else steo_release(period)
    if series_id in PRICE_BY_ID:
        return pink_sheet_release(period)
    if series_id in BOJ_BY_ID:
        return boj_release(period, BOJ_BY_ID[series_id].months_later)
    if series_id in BANXICO_BY_ID:
        return BANXICO_BY_ID[series_id].release(period)
    if series_id in AR_BY_ID:
        return indec_release(period)
    if series_id in INEGI_BY_ID:
        return INEGI_BY_ID[series_id].release(period)
    if series_id in WTO_BY_ID:  # the last day of the WTO's stated update month
        yearly = WTO_BY_ID[series_id].indicator.frequency == "Annual"
        return tariff_release(period) if yearly else volume_release(period)
    if source == "eia":
        return wpsr_release_date(period)
    if source == "treasury" and series_id in TREASURY_MONTHLY:
        return monthly_release(period)
    return None


def release_time(
    series_id: str,
    source: str,
    release_date: date,
    release_name: str | None = None,
) -> ReleaseTime | None:
    """The moment a release is published, or None when no hour is recorded for the series.

    `release_name` is the release the source files the series under (`release_clocks`).
    The calendar gives it only days the publisher gave: an estimated day has no hour.
    """
    if series_id in ENERGY_BY_ID:
        if ENERGY_BY_ID[series_id].release != GAS_STORAGE:
            # "normally released between 12:00 pm (noon) and 12:15 pm", its release schedule
            return ReleaseTime(_at(release_date, 12, 0, NEW_YORK), NEW_YORK, STEO_SOURCE)
        hour, minute = gas_storage_hour(release_date)
        return ReleaseTime(_at(release_date, hour, minute, NEW_YORK), NEW_YORK, GAS_SOURCE)
    if source == "eia":
        hour, minute = (12, 0) if release_date.weekday() == THURSDAY else (10, 30)
        return ReleaseTime(_at(release_date, hour, minute, NEW_YORK), NEW_YORK, EIA_SOURCE)
    if source == "treasury" and series_id in TREASURY_MONTHLY:
        return ReleaseTime(_at(release_date, 15, 0, NEW_YORK), NEW_YORK, TREASURY_SOURCE)
    clock = clock_for(source, release_name)
    if clock is None:
        return None
    return ReleaseTime(clock.at(release_date), clock.zone, clock.label)


def valid_zone(name: str) -> bool:
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return False
    return True


def to_local(moment: datetime, zone: str) -> datetime:
    """The same moment on the clock of an IANA zone such as Europe/Berlin or America/Toronto."""
    return moment.astimezone(ZoneInfo(zone))
