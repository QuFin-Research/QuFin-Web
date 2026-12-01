"""Read-time aliases: a series a country reads from another series, never stored twice (rule 16).

The euro area's members do not set a policy rate of their own: the ECB Governing Council sets one
for all of them (the deposit facility rate is the steering rate). Storing it once per member would
put 21 identical series in the store, and the duplicate check (rule 16) fails identical series. So
the rate is stored once, for the euro area, and each member reads it through an alias from its
euro adoption date. The alias is a derived series: the store lists it only when asked
(`list_series(aliases=True)`), `as_of` and the other reads resolve it to the target, and the
maintenance jobs (ingestion, release check, duplicate check, doctor) never see it.

A member's own national policy rate before it adopted the euro is not stored: the BIS holds none
for most of them (`app/data/bis_ids.py`), so an alias starts at the adoption date and a late
joiner has a short history (Bulgaria, from 2026), which the scorecard's observation floor handles
(rule S1). See docs/assumptions-register.md.
"""

from dataclasses import dataclass
from datetime import date

# The ECB deposit facility rate, as it is already stored for the euro area.
EURO_AREA_POLICY_RATE = "FM.D.U2.EUR.4F.KR.DFR.LEV"

# Euro adoption: 1 January of the year (the original eleven in 1999).
EURO_ADOPTION: dict[str, date] = {
    **dict.fromkeys(
        ("AT", "BE", "DE", "ES", "FI", "FR", "IE", "IT", "LU", "NL", "PT"), date(1999, 1, 1)
    ),
    "GR": date(2001, 1, 1),
    "SI": date(2007, 1, 1),
    "CY": date(2008, 1, 1),
    "MT": date(2008, 1, 1),
    "SK": date(2009, 1, 1),
    "EE": date(2011, 1, 1),
    "LV": date(2014, 1, 1),
    "LT": date(2015, 1, 1),
    "HR": date(2023, 1, 1),
    "BG": date(2026, 1, 1),
}


@dataclass(frozen=True)
class Alias:
    id: str  # QuFin id: ALIAS_<MEASURE>_<ISO2>
    country: str  # ISO2 of the member that reads the series
    concept: str
    target: str  # the stored series it is read from
    effective_from: date  # the first period the member may read


ALIASES: tuple[Alias, ...] = tuple(
    Alias(f"ALIAS_POLICY_{iso2}", iso2, "policy_rate", EURO_AREA_POLICY_RATE, adopted)
    for iso2, adopted in EURO_ADOPTION.items()
)
ALIAS_BY_ID: dict[str, Alias] = {a.id: a for a in ALIASES}


def catalog_id(series_id: str) -> str:
    """The catalog series behind an id: an alias's target, or the id itself."""
    alias = ALIAS_BY_ID.get(series_id)
    return alias.target if alias else series_id
