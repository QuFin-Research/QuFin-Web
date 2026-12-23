"""Read each recorded series at its source again and compare (rule 45).

The record says what the source offered on the day of the intake. The source has moved on since, so
newer periods are expected; its start, its frequency and the holes inside the recorded window are
not expected to change, and what is stored must keep up with it.
"""

from collections.abc import Callable, Sequence
from typing import Any

from sqlalchemy.orm import Session

from app.connectors.base import SourceError
from app.domain.intake import IntakeRecord, load_records
from app.jobs import probe
from app.jobs.intake_check import stored_periods
from app.jobs.publish import missing_in


def differences(rec: IntakeRecord, got: probe.Offered, stored: Sequence[Any]) -> list[str]:
    out = []
    for name, seen, recorded in (
        ("first", got.first.isoformat(), rec.offered_first),
        ("first from 1990", got.first_in_scope.isoformat(), rec.offered_first_in_scope),
        ("frequency", got.frequency, rec.frequency),
    ):
        if seen != recorded:
            out.append(f"{name}: the source offers {seen}, the record says {recorded}")
    if got.last.isoformat() < rec.offered_last:
        out.append(f"the source now ends {got.last}, the record says {rec.offered_last}")
    inside = sum(p.isoformat() <= rec.offered_last for p in got.missing)
    if str(inside) != rec.missing_periods:
        out.append(f"{inside} periods missing at the source, the record says {rec.missing_periods}")
    if stored:
        held = missing_in(list(stored), stored[0], stored[-1], rec.frequency)
        offered = sum(stored[0] <= p <= stored[-1] for p in got.missing)
        if held > offered:
            out.append(f"{held} periods missing in storage, {offered} at the source")
        newer = [p for p in got.periods if p > stored[-1]]
        if len(newer) > 1:  # one new period is the next refresh's work; rule 2 times it
            out.append(f"stored to {stored[-1]}, {len(newer)} periods behind the source")
    return out


def verify_coverage(
    session: Session, client_for: Callable[[str], Any], only: Sequence[str] = ()
) -> tuple[list[str], dict[str, str]]:
    """One line per series, and the failures by series."""
    records = load_records()
    lines: list[str] = []
    failures: dict[str, str] = {}
    clients: dict[str, Any] = {}
    try:
        for series_id in only or sorted(records):
            rec, source = records.get(series_id), probe.source_of(series_id)
            if rec is None or source is None:
                failures[series_id] = "no record or no probe"
            else:
                if source not in clients:
                    clients[source] = client_for(source)
                try:
                    got = probe.probe(series_id, clients[source])
                    wrong = differences(rec, got, stored_periods(session, series_id))
                    if wrong:
                        failures[series_id] = "; ".join(wrong)
                except (SourceError, ValueError) as exc:
                    failures[series_id] = f"probe: {exc}"
            if series_id in failures:
                lines.append(f"{series_id:<28} FAIL {failures[series_id]}")
            else:
                lines.append(f"{series_id:<28} ok {got.first_in_scope}..{got.last}")
    finally:
        for client in clients.values():
            client.close()
    return lines, failures
