"""What a reader must know before using a series (rule 46): one list, shown wherever it is shown.

Nothing is typed here twice. Each disclaimer is read from the place the issue is already recorded:
the break register (rule 42), the match and history notes (rules 39 and 40), the reason for missing
periods in the intake record (rule 45), and the declarations that say a series is calculated or
joined by QuFin.
"""

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

from app.data.aliases import catalog_id
from app.data.au_ids import ABS_BY_ID, RBA_BY_ID
from app.data.banxico_ids import BANXICO_BY_ID
from app.data.contract_records import BREAKS
from app.data.ecb_reserves_ids import ECB_RESERVES_XGOLD
from app.data.gap_ids import BCB_BY_ID
from app.data.hk_ids import HK_BY_ID
from app.data.imf_flow_ids import IMF_FLOW_BY_ID
from app.data.imf_outlook_archive import OLDER_YEARS
from app.data.macro_catalog import BY_ID
from app.data.match_quality import HISTORY_NOTES, match_of
from app.data.mof_ids import MOF_BY_ID
from app.data.money_archive import OLDER_MONEY
from app.data.my_ids import MY_BY_ID
from app.data.nz_ids import NZ_BY_ID
from app.data.oecd_bop_archive import OLDER_QUARTERS as OLDER_BALANCES
from app.data.producer_price_archive import OLDER_MONTHS
from app.data.public_finance_archive import OLDER_QUARTERS as OLDER_FINANCES
from app.data.se_ids import SE_BY_ID, SE_EARLIER
from app.data.statcan_ids import BOC_EARLIER, EARLIER
from app.data.trade_volume_archive import OLDER_QUARTERS as OLDER_VOLUMES
from app.domain.intake import load_records
from app.jobs.older_history import OLDER_COPIES

DisclaimerKind = Literal["missing", "calculated", "merged", "break", "match", "history"]
JOINED = "table boundary"  # the break kind of a join of two tables
MERGED_TEXT = (
    "Older periods come from an earlier table or another publisher of the same measure; QuFin "
    "joins them to the present series."
)


@dataclass(frozen=True)
class Disclaimer:
    kind: DisclaimerKind
    text: str


def _calculated() -> dict[str, str]:
    """Every series whose stored value is worked out by QuFin, not published as it stands."""
    less = "Calculated by QuFin: one published figure less another."
    share = "Calculated by QuFin: one published figure as a percent of another."
    total = "Calculated by QuFin: published parts added up."
    out = {i: less for i, s in IMF_FLOW_BY_ID.items() if s.minus_key}
    out |= {"TREAS_RESERVES_XGOLD": less, ECB_RESERVES_XGOLD.id: less}
    out |= {i: share for i, my in MY_BY_ID.items() if my.over}
    out |= {i: share for i, nz in NZ_BY_ID.items() if nz.over}
    out |= {i: total for i, s in SE_BY_ID.items() if s.also}
    out |= {
        i: "Calculated by QuFin: published parts added or taken away."
        for i, s in HK_BY_ID.items()
        if s.also
    }
    out |= {
        i: "Calculated by QuFin: the published monthly changes joined into an index."
        for i, s in BCB_BY_ID.items()
        if s.chained
    }
    out |= {
        i: "Calculated by QuFin: each month is the published running total for the year less the "
        "month before."
        for i, s in BANXICO_BY_ID.items()
        if s.year_to_date
    }
    return {i: text for i, text in out.items() if i in BY_ID}


CALCULATED: dict[str, str] = _calculated()
MERGED: frozenset[str] = frozenset(
    i
    for i in (
        *(b.series_id for b in BREAKS if b.kind == JOINED),
        *OLDER_COPIES,
        *OLDER_BALANCES,
        *OLDER_FINANCES,
        *OLDER_VOLUMES,
        *OLDER_MONEY,
        *OLDER_MONTHS,
        *OLDER_YEARS,
        *EARLIER,
        *SE_EARLIER,
        *BOC_EARLIER,
        *(i for i, s in IMF_FLOW_BY_ID.items() if s.older[0]),
        *(i for i, s in HK_BY_ID.items() if s.older),
        *(i for i, s in ABS_BY_ID.items() if s.segments),
        *(i for i, s in RBA_BY_ID.items() if s.history),
        *(i for i, s in MOF_BY_ID.items() if s.earlier),
    )
    if i in BY_ID
)


def _plain(text: str) -> str:
    """The register's "OPEN:" marks a question nobody has settled; say so to a reader."""
    return re.sub(r"\bO(?:PEN|pen): ", "Not settled: ", text).strip()


@lru_cache(maxsize=1)
def _missing() -> dict[str, str]:
    """The reason recorded for the periods a series lacks. The records are read once per run."""
    return {
        i: f"{r.missing_periods} missing period{'s' if r.missing_periods != '1' else ''}. "
        f"{_plain(r.missing_reason)}"
        for i, r in load_records().items()
        if r.missing_periods not in ("", "0")
    }


@lru_cache(maxsize=1)
def _breaks() -> dict[str, tuple[Disclaimer, ...]]:
    out: dict[str, tuple[Disclaimer, ...]] = {}
    for b in sorted(BREAKS, key=lambda x: x.effective):
        joined = b.kind == JOINED
        what = "Joined" if joined else b.kind.capitalize()
        text = f"{what} at {b.effective:%B %Y}: {_plain(b.difference)}"
        kind: DisclaimerKind = "merged" if joined else "break"
        out[b.series_id] = (*out.get(b.series_id, ()), Disclaimer(kind, text))
    return out


def disclaimers_for(series_id: str) -> tuple[Disclaimer, ...]:
    """Everything recorded against a series, the gravest first; empty when nothing is."""
    sid = catalog_id(series_id)
    found: list[Disclaimer] = []
    if sid in _missing():
        found.append(Disclaimer("missing", _missing()[sid]))
    if sid in CALCULATED:
        found.append(Disclaimer("calculated", CALCULATED[sid]))
    registered = _breaks().get(sid, ())
    if sid in MERGED and not any(d.kind == "merged" for d in registered):
        found.append(Disclaimer("merged", MERGED_TEXT))
    found += registered
    match = match_of(sid)
    if match.note:
        found.append(Disclaimer("match", _plain(match.note)))
    if sid in HISTORY_NOTES:
        found.append(Disclaimer("history", _plain(HISTORY_NOTES[sid])))
    return tuple(found)


def disclaimer_section(text: str) -> str:
    """The disclaimers of every series a pack names, to be read before any conclusion."""
    named = sorted({i for i in re.findall(r"`([A-Za-z0-9_.]+)`", text) if catalog_id(i) in BY_ID})
    rows = [f"- `{i}` ({d.kind}): {d.text}" for i in named for d in disclaimers_for(i)]
    if not rows:
        return ""
    head = "## Disclaimers\n\nRead these before drawing any conclusion (rule 46).\n\n"
    return "\n" + head + "\n".join(rows) + "\n"
