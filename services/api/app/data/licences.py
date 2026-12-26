"""Which series still need a commercial licence, shown to users as "License".

The owner's decision (22 Dec 2026): load every source, and tag the data whose publisher has not
yet given written permission for use in a paid product. The tag is honest about status, it does
not claim the data is unlicensed or cleared. When a publisher's permission arrives, remove its
row here and the tag disappears (record the date in `docs/licence-register.md`, rule 7).
"""

from app.data.aliases import catalog_id
from app.data.commodity_ids import PRICE_SERIES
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


_REFINITIV = (
    "The Riksbank's own data are free to reuse, but it names Refinitiv as the source of its "
    "market rates: confirm Refinitiv's terms before any commercial use."
)
_PINK_SHEET = (
    "World Bank price file: its page names no licence for it, and it lists Bloomberg, exchanges "
    "and other price providers as sources (read 26 Dec 2026). Confirm before any commercial use."
)
# One series of a publisher that is otherwise cleared -> why its licence is still open.
PENDING_SERIES: dict[str, str] = {
    "BCB_24369": (
        "Brazil's unemployment rate is produced by IBGE, and the central bank's open data portal "
        "does not list it. IBGE's terms could not be read (its site refused, 24 Dec 2026)."
    ),
    "STATCAN_NEW_HOME_SALES": (
        "Canada Mortgage and Housing Corporation's data, under its own licence agreement. Its site "
        "refused QuFin (26 Dec 2026), so the terms are not read."
    ),
    "OECD_BCI_USA": (
        "The OECD builds this from the ISM manufacturing survey, which is proprietary: turned back "
        "into a PMI it gives ISM's own figures, such as 29.4 for May 1980 (compared 26 Dec 2026). "
        "Needs a licence from ISM for commercial use."
    ),
    "RIKSBANK_GVB_2Y": _REFINITIV,
    "RIKSBANK_TB_3M": _REFINITIV,
    **{s.id: _PINK_SHEET for s in PRICE_SERIES},
}

# Short publisher name -> what its terms ask for if QuFin is ever sold. No licence to obtain, but
# a condition to meet; shown on the Data sources page. Sources: docs/licence-register.md.
COMMERCIAL_CONDITIONS: dict[str, str] = {
    "BoC": (
        "Paying customers must be told, before they buy, that this data comes from the Bank of "
        "Canada's free website."
    ),
    "Bundesbank": "Commercial use allowed. Name the source and leave the figures unmodified.",
    "BIS": "No extra charge for BIS data: it must not be a separately priced item.",
    "SingStat": (
        "Commercial use allowed. Name the source, link the Singapore Open Data Licence, and "
        "suggest no endorsement."
    ),
    "Stats NZ": (
        "Commercial use allowed under CC BY 4.0. Name Stats NZ, link the licence and say when "
        "the data were adapted."
    ),
    "BCB": (
        "Trade balance: commercial use allowed under the Open Database License (ODbL), with a "
        "notice; a database adapted from it and shown publicly must be offered under the ODbL "
        "too. Unemployment rate: produced by IBGE, whose terms are not read yet."
    ),
}


def licence_reason(series_id: str, publisher: str | None, source_name: str | None) -> str | None:
    """Why this series needs a licence, or None when none is known to be needed."""
    if series_id in PENDING_SERIES:
        return PENDING_SERIES[series_id]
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
