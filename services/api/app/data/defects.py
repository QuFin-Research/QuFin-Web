"""Governance defect records (rule 44).

Each failure is recorded with what went wrong, the series, the date, the root cause and the
detector that makes the same class fail loudly next time. An incident is `resolved` only when
its detector exists: a test (`test:<path>::<name>`), a health-engine check (`doctor:<method>`),
or a job (`job:<path>`). Until then it stays `open` and the detector is written as
`pending:<what is needed>`. The doctor reports every open record.
"""

from dataclasses import dataclass
from datetime import date
from typing import Literal


@dataclass(frozen=True)
class Defect:
    id: str
    found_on: date
    failure: str
    series: str
    root_cause: str
    detector: str
    status: Literal["resolved", "open"]


_DAY = date(2026, 12, 19)
DEFECTS: tuple[Defect, ...] = (
    Defect(
        "D-2026-12-19-01",
        _DAY,
        "History cut at 1992 by a hard-coded start",
        "six Census housing vacancy and resales series",
        "The Census start was set to 1992 in the connector and the catalog, later than the "
        "source's history and than rule 33's 1990.",
        "test:tests/test_defect_detectors.py::test_no_history_start_is_later_than_the_default",
        "resolved",
    ),
    Defect(
        "D-2026-12-19-02",
        _DAY,
        "Series loaded before its source's data began, never reloaded",
        "eleven BIS global liquidity series",
        "A series was loaded once and its first period never compared with what the source offers.",
        "doctor:contract_rules",
        "resolved",
    ),
    Defect(
        "D-2026-12-19-03",
        _DAY,
        "Older tables of the same producer never searched",
        "Statistics Canada retail, permits, orders, wholesale; Bank of Canada yields",
        "A short series was accepted when the producer's archived tables held the rest (rule 40).",
        "doctor:contract_rules",
        "resolved",
    ),
    Defect(
        "D-2026-12-19-04",
        _DAY,
        "Only the newest releases read; ten years per release",
        "four ABS government finance series",
        "Each annual release holds ten years and only the five newest were read.",
        "doctor:contract_rules",
        "resolved",
    ),
    Defect(
        "D-2026-12-19-05",
        _DAY,
        "The API starts later than the producer's own files",
        "four Census construction spending series",
        "The EITS API holds 2002 on; the Bureau's history workbooks hold 1993 on.",
        "doctor:contract_rules",
        "resolved",
    ),
    Defect(
        "D-2026-12-19-06",
        _DAY,
        "Joins between tables recorded as notes, not as break events",
        "Canada, Australia and RBA series built from several tables",
        "No break register existed (rule 42).",
        "test:tests/test_contract.py::"
        "test_every_series_the_code_joins_from_several_tables_has_a_registered_break",
        "resolved",
    ),
    Defect(
        "D-2026-12-19-07",
        _DAY,
        "Scheduled refresh stopped; series a month behind their producers",
        "ECB balance of payments and HICP, ONS, OECD CLI China, Eurostat household consumption",
        "The refresh ran on a schedule that depends on one machine; nothing independent of "
        "ingestion checked that it still ran (rule 2).",
        "job:app/jobs/daily_check.py",
        "resolved",
    ),
    Defect(
        "D-2026-12-23-01",
        date(2026, 12, 23),
        "Late starts accepted and described as the source's own without the search for older "
        "data; holes inside a series not found; no per-series held-versus-offered record",
        "Hong Kong consumer prices (underlying), retail sales, HIBOR, unemployment, employment",
        "The rules were prose: nothing stopped a load that skipped them, and the doctor compared "
        "the stored series with a declaration the analyst typed, never with the source (rule 45).",
        "doctor:intake_gate",
        "resolved",
    ),
    Defect(
        "D-2026-12-23-02",
        date(2026, 12, 23),
        "D-2026-12-23-01 was closed too early: the intake gate reported after the load and could "
        "be passed with an edited exempt list, repeated searches or stock phrases; a routine "
        "update was reported as an error",
        "every series added under rule 45",
        "The gate was tested only on what it was built to catch; nobody tried to get past it.",
        "test:tests/test_gates.py::test_the_planted_fault_is_caught",
        "resolved",
    ),
    Defect(
        "D-2026-12-23-03",
        date(2026, 12, 23),
        "Any load was written as it came: truncated, in another unit or dated in the future",
        "every series",
        "No check stood between the connector and the store (rule 41).",
        "test:tests/test_gates.py::test_the_planted_fault_is_caught",
        "resolved",
    ),
    Defect(
        "D-2026-12-26-01",
        date(2026, 12, 26),
        "Prices missing on 3,336 days, and four series said to start before their first value",
        "DHHNGSP, DCOILWTICO, DCOILBRENTEU; PCEC96, NEWORDER, ISRATIO, CLVMNACSCAB1GQIT",
        "A period the source lists without a value was counted as held, so blanks passed for "
        "history. FRED blanked the prices before QuFin first loaded them, and the hole check read "
        "no daily series.",
        "doctor:withdrawn",
        "resolved",
    ),
    Defect(
        "D-2026-12-31-01",
        date(2026, 12, 31),
        "The scheduled daily check was stopped before its end on five days in a row, and 20 OECD "
        "series were reported as different from their source when the OECD had refused to answer",
        "the daily check of 27 to 31 Dec 2026; OECD series read after the 60th request",
        "It read every recorded series in one run while their number grew from 231 to 1,071 and "
        "its limit stayed at 30 minutes; it asked the OECD outside the hourly request budget; and "
        "no answer was counted as a difference.",
        "test:tests/test_source_check.py",
        "resolved",
    ),
    Defect(
        "D-2026-12-31-02",
        date(2026, 12, 31),
        "The calendar gave 182 series an exact release minute on a day it had only estimated; 86 "
        "fell on a weekend, and the US jobs report was shown on 6 January instead of 8 January",
        "scheduled releases of publishers whose coming days no supplier lists",
        "The publisher's usual hour was added to a day taken from the usual lag, and the admin "
        "page called it the publisher's hour.",
        "test:tests/test_official_dates.py",
        "resolved",
    ),
    Defect(
        "D-2026-12-31-03",
        date(2026, 12, 31),
        "One supplier that was down or retrying held every later release for up to 90 minutes, "
        "and nothing reported a release that had not arrived",
        "the automatic refresh, all suppliers",
        "One run asked the suppliers one after another and slept out each retry inside it.",
        "test:tests/test_lanes.py",
        "resolved",
    ),
    Defect(
        "D-2027-01-01-01",
        date(2027, 1, 1),
        "The calendar showed days QuFin had worked out as confirmed, some with an exact hour, "
        "and marked no release that was past its day",
        "released figures of suppliers that keep no record of the release day",
        "Every released row was called confirmed whatever its day came from, and the page knew "
        "only out or to come.",
        "test:tests/test_release_clocks.py",
        "resolved",
    ),
)
