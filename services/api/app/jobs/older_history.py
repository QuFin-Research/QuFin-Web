"""Older periods of a series that its present source no longer carries.

The OECD kept New Zealand figures from the same producers for longer, and FRED still serves them.
They are used only where the numbers were compared over every shared period and are the same
measure (rules 33 and 40); the present source wins for any period in both. Read on 24 Dec 2026:

- Retail sales, current prices: equal to Stats NZ's series in every quarter from 1995 Q3 to 2017 Q2;
  later quarters differ by revisions made after the OECD's copy stopped.
- Broad money: equal to the IMF's series in all 131 shared months (2013-01 to 2023-11).

- Mexico's factory prices: INEGI's figures are the OECD's times one fixed number, equal to twelve
  digits in all 359 shared months (1994-01 to 2023-11), compared on 29 Dec 2026.

China, compared on 26 Dec 2026 with the statistics office's own releases: the OECD's copy equals
them in every month checked (output growth for June and November 2023; retail sales for December
2022 and June 2023).
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from app.connectors.fred import FredClient, FredError
from app.core.config import get_settings

type Older = Callable[[str, date | None], list[tuple[date, float]]]


@dataclass(frozen=True)
class OlderCopy:
    fred_id: str
    factor: float  # FRED's unit to the unit stored
    before: date  # first period the present source holds
    minus: float = 0.0  # taken off first: 100 turns "previous year = 100" into a growth rate


OLDER_COPIES: dict[str, OlderCopy] = {
    "STATSNZ_RETAIL_SALES": OlderCopy("SLRTTO02NZQ189S", 1e-6, date(1995, 7, 1)),
    "IMF_BROAD_MONEY_NZL": OlderCopy("MABMM301NZM189N", 1.0, date(2013, 1, 1)),
    "INEGI_PPI_MANUFACTURING": OlderCopy("MEXPPDMMINMEI", 0.78778934977800, date(1994, 1, 1)),
    "NBS_INDUSTRIAL_OUTPUT_YOY": OlderCopy("CHNPRINTO01IXPYM", 1.0, date(2023, 12, 1), 100.0),
    "NBS_RETAIL_SALES": OlderCopy("CHNSLRTTO02MLM", 1e-6, date(2023, 11, 1)),
}


def older_from_fred(series_id: str, start: date | None = None) -> list[tuple[date, float]]:
    """The periods before the present source begins; empty for a series with no older copy."""
    copy = OLDER_COPIES.get(series_id)
    if copy is None or (start is not None and start >= copy.before):
        return []
    settings = get_settings()
    if settings.fred_api_key is None:
        raise FredError(f"{series_id}: its older periods need QUFIN_FRED_API_KEY")
    with FredClient(settings.fred_api_key.get_secret_value(), settings.fred_base_url) as client:
        vintages = client.vintages(copy.fred_id, start)
    newest = {v.period: v.value for v in vintages}  # a value withdrawn since is not used
    return [
        (p, round((v - copy.minus) * copy.factor, 6))
        for p, v in sorted(newest.items())
        if v is not None and p < copy.before
    ]
