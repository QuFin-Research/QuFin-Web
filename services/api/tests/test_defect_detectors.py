"""Rule 44: every resolved defect names a detector that exists; and the detectors themselves."""

import re
from pathlib import Path

from app.data.bea_ids import BEA_HISTORY_START
from app.data.census_ids import CENSUS_HISTORY_START
from app.data.defects import DEFECTS
from app.data.gap_ids import HISTORY_START
from app.data.macro_catalog import DEFAULT_OBSERVATION_START
from app.data.worldbank_ids import HISTORY_START as WORLDBANK_START

API = Path(__file__).resolve().parents[1]


def test_no_history_start_is_later_than_the_default():
    """D-2026-12-19-01: a hard-coded start must never cut history the rule 33 default loads."""
    for start in (CENSUS_HISTORY_START, BEA_HISTORY_START, HISTORY_START, WORLDBANK_START):
        assert start <= DEFAULT_OBSERVATION_START
    pattern = re.compile(r"start or date\((\d{4}), (\d+), (\d+)\)")
    for path in (API / "app" / "connectors").glob("*.py"):
        for found in pattern.finditer(path.read_text(encoding="utf-8")):
            year = int(found.group(1))
            assert year <= DEFAULT_OBSERVATION_START.year, f"{path.name} starts at {year}"


def test_every_resolved_defect_names_a_detector_that_exists():
    for d in DEFECTS:
        assert d.root_cause and d.failure and d.series, d.id
        kind, _, name = d.detector.partition(":")
        if d.status == "open":
            assert kind == "pending", d.id
            continue
        if kind == "test":
            path, _, test = name.partition("::")
            assert test in (API / path).read_text(encoding="utf-8"), d.id
        elif kind == "doctor":
            assert f"def {name}(" in (API / "app/jobs/doctor.py").read_text(encoding="utf-8"), d.id
        elif kind == "job":
            assert (API / name).exists(), d.id
        else:
            raise AssertionError(f"{d.id}: a resolved defect needs a detector, not {kind}")
