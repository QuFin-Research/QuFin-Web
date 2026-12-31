"""A sample candidate for the staging tests.

The staging, measurement and promotion tests use this synthetic IMF candidate: consumer prices
for Germany, timed against the Eurostat series that serves the pair.
"""

from app.data.candidates import CANDIDATE_BY_ID, Candidate
from app.data.macro_ids import IMF_CPI_FLOW, IMF_CPI_KEY

DE = Candidate(
    id="CAND_IMF_CPI_DEU",
    country="DE",
    concept="consumer_prices",
    source="imf",
    producer="global",
    area="DEU",
    serves="ESTAT_HICP_DE",
    flow=IMF_CPI_FLOW,
    key=IMF_CPI_KEY.format(area="DEU"),
)


def register(monkeypatch, *candidates: Candidate) -> None:
    """Name the candidates in the registry for the length of a test."""
    for c in candidates:
        monkeypatch.setitem(CANDIDATE_BY_ID, c.id, c)


def plant_canary(session) -> None:
    """The series `staged_check` proves itself on, three quarters, one revised."""
    from datetime import UTC, date, datetime

    from app.jobs.staged_check import CANARY
    from app.stores.macro import OPEN_END, MacroObservationRow, MacroSeriesRow

    series_id, period, older = CANARY
    first, eve, seen = date(2026, 6, 30), date(2026, 12, 21), date(2026, 12, 22)
    session.add(
        MacroSeriesRow(
            id=series_id, source="eurostat", title="x", units="Index", frequency="Quarterly",
            seasonal_adjustment="SA", country="MT", dimension="labour", lifecycle="live",
            ingested_at=datetime(2026, 12, 31, tzinfo=UTC),
        )
    )  # fmt: skip
    session.flush()
    for p, start, end, value in (
        (date(2025, 10, 1), first, OPEN_END, 132.4),
        (period, first, eve, older),
        (period, seen, OPEN_END, 138.2),
        (date(2026, 7, 1), seen, OPEN_END, 138.1),
    ):
        session.add(
            MacroObservationRow(
                series_id=series_id, period=p, realtime_start=start, realtime_end=end, value=value
            )
        )
    session.commit()
