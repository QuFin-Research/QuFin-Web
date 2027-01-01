"""What QuFin knows about a release day, said plainly (rules 9 and 12).

An estimated day is still kept in the calendar, because the refresh must know roughly when to ask.
What a reader is shown depends on why there is no publisher's day:

- confirmed: the publisher gave the day, or states the rule it follows; the hour only if it did;
- estimated: a day worked out from the usual lag, shown as that;
- not_scheduled: the publisher releases it in no scheduled calendar, so no day is shown;
- unavailable: there may be a day and QuFin does not have it, with the reason; no day is shown.
"""

from typing import Literal

from app.data.release_times import ESTIMATED

ScheduleStatus = Literal["confirmed", "estimated", "not_scheduled", "unavailable"]

# Suppliers whose missing days have a known cause. A supplier not here gives "estimated".
WHY_UNAVAILABLE = {
    "eurostat": "no release in Eurostat's calendar is matched to it",
    "imf": "the IMF release calendar does not list this dataset",
    "oecd": "the OECD release page refused (403)",
    "statcan": "Statistics Canada's page read lists only the next two weeks",
    "statsnz": "Stats NZ's calendar has not been checked yet",
}


def schedule_status(
    released: bool, time_source: str | None, source: str, frequency: str
) -> tuple[ScheduleStatus, str | None]:
    """The status of one calendar row, and the note shown where no day is."""
    if released or time_source != ESTIMATED:
        return "confirmed", None
    if source == "worldbank" and frequency.lower().startswith("annual"):
        return "not_scheduled", "Annual, no scheduled time"
    if reason := WHY_UNAVAILABLE.get(source):
        return "unavailable", f"No date: {reason}"
    return "estimated", None
