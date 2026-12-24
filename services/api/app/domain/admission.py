"""May this series be stored at all? The part of rule 45 the store asks before a first load."""

from collections.abc import Mapping
from datetime import date

from app.data.macro_catalog import BY_ID
from app.data.match_quality import HISTORY_NOTES
from app.domain.intake import IntakeRecord, exempt_series, load_records, record_problems


def needs_record(series_id: str) -> bool:
    """A catalog series added since rule 45, or an older one that has been revisited."""
    return series_id in BY_ID and series_id not in exempt_series()


def admission_problems(
    series_id: str, today: date, records: Mapping[str, IntakeRecord] | None = None
) -> list[str]:
    """Why a series may not be loaded yet: its record of what the source offers is missing or
    incomplete. What is held is filled in after the load, so it is not asked for here."""
    if not needs_record(series_id):
        return []
    rec = (load_records() if records is None else records).get(series_id)
    if rec is None:
        return ["no intake record: run `intake-draft` and complete it first (rule 45)"]
    return record_problems(rec, series_id in HISTORY_NOTES, today, held=False)
