"""The coverage contract (rule 41), the break register (rule 42) and remediation records (rule 43).

Each rule enforces in two phases (rulebook Appendix D): report-only until the owner records the
phase-two phrase in the Change cell of an Appendix C row. The phrase in the rule book is the only
switch: no setting, environment variable or file turns enforcement on.
"""

import csv
from dataclasses import dataclass
from datetime import date
from itertools import pairwise
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.contract_records import (
    BREAKS,
    REGISTERED_ON,
    REMEDIATIONS,
    expected_break_series,
)
from app.data.macro_catalog import DEFAULT_OBSERVATION_START
from app.stores.contract import RemediationRow, SeriesBreakRow
from app.stores.macro import MacroSeriesRow
from app.stores.source_decisions import SourceStore

REPO_ROOT = Path(__file__).resolve().parents[4]
RULEBOOK = REPO_ROOT / "RULEBOOK.md"
DECLARATIONS = REPO_ROOT / "docs" / "coverage-declarations.csv"
PHRASES = {
    "41": "Population complete: coverage declarations",
    "42": "Population complete: break register",
    "43": "Population complete: remediation records",
}


def enforced(rule: str, rulebook: Path = RULEBOOK) -> bool:
    """True when Appendix C holds the rule's phase-two phrase in a row's Change cell."""
    phrase = PHRASES[rule]
    if not rulebook.exists():
        return False
    text = rulebook.read_text(encoding="utf-8").replace("\r\n", "\n")
    if "## Appendix C." not in text:
        return False
    log = text.split("## Appendix C.", 1)[1].split("## Appendix D.", 1)[0]
    for line in log.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) >= 3 and phrase in cells[2]:
            return True
    return False


@dataclass(frozen=True)
class Defect:
    rule: str
    series_id: str
    detail: str


def coverage_defects(session: Session) -> list[Defect]:
    """Rule 41: every live series has a declaration, the rule 40 record, and a stored history
    that matches it."""
    out: list[Defect] = []
    for row in session.scalars(
        select(MacroSeriesRow).where(MacroSeriesRow.lifecycle == "live").order_by(MacroSeriesRow.id)
    ):
        if (
            row.declared_first is None
            or row.declared_last is None
            or not row.declared_frequency
            or row.declaration_date is None
        ):
            out.append(Defect("41", row.id, "no coverage declaration"))
            continue
        if not row.declaration_ref:
            out.append(Defect("41", row.id, "no rule 40 both-ends record"))
        first = max(DEFAULT_OBSERVATION_START, row.declared_first)
        if row.first_period is None or row.first_period > first:
            out.append(
                Defect(
                    "41",
                    row.id,
                    f"stored from {row.first_period}, the source offers from {first}",
                )
            )
        if row.last_period is None or row.last_period < row.declared_last:
            out.append(
                Defect(
                    "41",
                    row.id,
                    f"stored to {row.last_period}, the source offers to {row.declared_last}",
                )
            )
        # FRED adds "End of Quarter" and the like to the stored word; that is not a difference.
        if row.declared_frequency.split(",")[0] != row.frequency.split(",")[0]:
            out.append(
                Defect(
                    "41",
                    row.id,
                    f"stored as {row.frequency}, the source is {row.declared_frequency}",
                )
            )
    return out


@dataclass(frozen=True)
class SourceChange:
    series_id: str  # the series that took over
    effective: date
    detail: str


def source_changes(session: Session) -> list[SourceChange]:
    """Every pair whose source changed (rule 38): the earlier series is retired, read-only, and
    never spliced (rule 16), so the new series starts a new history at the change."""
    grouped: dict[tuple[str, str], list] = {}
    for d in SourceStore(session).all():
        grouped.setdefault((d.country, d.concept), []).append(d)
    out = []
    for decisions in grouped.values():
        for older, newer in pairwise(decisions):
            if older.series_id != newer.series_id and older.effective_to is not None:
                out.append(
                    SourceChange(
                        newer.series_id,
                        newer.effective_from,
                        f"{older.source} {older.series_id} (retired, read-only) then "
                        f"{newer.source} {newer.series_id}",
                    )
                )
    return out


def break_defects(session: Session) -> list[Defect]:
    """Rule 42: every series the code joins from several tables has a registered break."""
    registered = set(session.scalars(select(SeriesBreakRow.series_id)))
    live = set(session.scalars(select(MacroSeriesRow.id).where(MacroSeriesRow.lifecycle == "live")))
    expected = dict(expected_break_series())
    for change in source_changes(session):
        expected.setdefault(change.series_id, "a source change")
    return [
        Defect("42", sid, f"{why}; no break is registered")
        for sid, why in sorted(expected.items())
        if sid in live and sid not in registered
    ]


def remediation_defects(session: Session) -> list[Defect]:
    """Rule 43: every recorded remediation has before and after catalog versions and periods."""
    out: list[Defect] = []
    for r in session.scalars(select(RemediationRow)):
        if not (r.catalog_version_before and r.catalog_version_after and r.periods and r.source):
            out.append(Defect("43", r.series_id, f"record {r.id} is incomplete"))
    return out


def contract_failures(session: Session) -> dict[str, str]:
    """Series that fail the coverage contract, for the status check: empty until rule 41 is
    enforced (phase one is report-only)."""
    if not enforced("41"):
        return {}
    return {d.series_id: d.detail for d in coverage_defects(session)}


def register(session: Session, version: str) -> dict[str, int]:
    """Load the reviewed break and remediation records, and the coverage declarations file."""
    counts = {"breaks": 0, "remediations": 0, "declarations": 0}
    for b in BREAKS:
        session.merge(
            SeriesBreakRow(
                series_id=b.series_id,
                effective=b.effective,
                kind=b.kind,
                source=b.source,
                adjustment_factor=None,
                adjustment_applied="none",
                difference=b.difference,
                registered_on=REGISTERED_ON,
            )
        )
        counts["breaks"] += 1
    for change in source_changes(session):
        session.merge(
            SeriesBreakRow(
                series_id=change.series_id,
                effective=change.effective,
                kind="source change",
                source=change.detail,
                adjustment_factor=None,
                adjustment_applied="none",
                difference="The new source starts later; the earlier history stays in the retired "
                "series and is never spliced (rule 16). Definitions may differ.",
                registered_on=REGISTERED_ON,
            )
        )
        counts["breaks"] += 1
    for r in REMEDIATIONS:
        for sid in r.series:
            session.merge(
                RemediationRow(
                    id=r.id,
                    series_id=sid,
                    done_on=r.done_on,
                    kind=r.kind,
                    periods=r.periods,
                    source=r.source,
                    catalog_version_before=version,
                    catalog_version_after=version,
                    note=r.note,
                )
            )
            counts["remediations"] += 1
    if DECLARATIONS.exists():
        with DECLARATIONS.open(encoding="utf-8", newline="") as f:
            for rec in csv.DictReader(f):
                row = session.get(MacroSeriesRow, rec["series_id"])
                if row is None:
                    continue
                row.declared_first = date.fromisoformat(rec["declared_first"])
                row.declared_last = date.fromisoformat(rec["declared_last"])
                row.declared_frequency = rec["declared_frequency"]
                row.declaration_date = date.fromisoformat(rec["declaration_date"])
                row.declaration_ref = rec["evidence"]
                counts["declarations"] += 1
    session.commit()
    return counts
