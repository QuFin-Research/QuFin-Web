"""Which series still need a commercial licence, shown to users as "License".

The owner's decision (22 Dec 2026): load every source, and tag the data whose publisher has not
yet given written permission for use in a paid product. The tag is honest about status, it does
not claim the data is unlicensed or cleared. When a publisher's permission arrives, remove its
row here and the tag disappears (record the date in `docs/licence-register.md`, rule 7).
"""

from app.data.aliases import catalog_id
from app.data.credits import short_name
from app.data.macro_catalog import BY_ID

# Short publisher name -> why the licence is still open.
PENDING_PUBLISHERS: dict[str, str] = {
    "IMF": (
        "IMF terms: reuse with attribution; commercial reuse needs written permission "
        "(copyright@imf.org). Request sent 1 Dec 2026, no reply recorded."
    ),
    "OECD": (
        "OECD terms of 1 July 2024 restrict some uses; written permission not yet requested "
        "or received for a paid product."
    ),
    "SNB": "Swiss National Bank terms: non-commercial use only; permission needed.",
    "BoJ": "Bank of Japan notice blocks commercial copying; request sent 16 Dec 2026.",
    "WTO": "WTO terms: permission needed for commercial use; request sent 10 Dec 2026.",
    "NBS": "China NBS terms: permission needed; request sent 17 Dec 2026.",
    "C&SD": (
        "Hong Kong Census and Statistics Department: no terms page found for its data service "
        "(23 Dec 2026); read the terms before any commercial use."
    ),
    "U. Michigan": "Free for research or internal use only; a paid platform needs a licence.",
    "Moody's": "Proprietary data licensed to FRED; confirm terms before commercial display.",
}


def licence_reason(series_id: str, publisher: str | None, source_name: str | None) -> str | None:
    """Why this series needs a licence, or None when none is known to be needed."""
    entry = BY_ID.get(catalog_id(series_id))
    # BIS keeps its conditions in the catalog note, but the owner decided not to tag it.
    if entry is not None and entry.licence_note and entry.source != "bis":
        return entry.licence_note
    key = publisher or source_name
    if key is None:
        return None
    parts = [short_name(p.strip()) for p in key.split(";")]
    for part in parts:
        if part in PENDING_PUBLISHERS:
            return PENDING_PUBLISHERS[part]
    return None
