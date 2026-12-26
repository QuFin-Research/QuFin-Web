"""The written procedures name only commands, files and rules that exist (rules 24 and 27)."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
PAGES = sorted((ROOT / "docs" / "procedures").glob("*.md"))
CLI = (ROOT / "services" / "api" / "app" / "cli.py").read_text(encoding="utf-8")
BOOK = (ROOT / "RULEBOOK.md").read_text(encoding="utf-8")


def test_the_procedures_are_there():
    assert {"load-series.md", "coverage-audit.md", "change-review.md", "country-brief.md"} <= {
        p.name for p in PAGES
    }


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.stem)
def test_a_procedure_names_only_what_exists(page: Path):
    text = page.read_text(encoding="utf-8")
    assert "## Done when" in text
    commands = set(re.findall(r"app\.cli ([a-z][a-z-]+)", text)) - {"ingest-"}
    assert commands
    for command in commands:
        assert re.search(rf"add_parser\(\s*\"{command}\"", CLI), command
    for path in re.findall(r"`((?:docs|scripts)/[\w./-]+)`", text):
        assert (ROOT / path).exists(), path
    for name in re.findall(r"`(\w+\.py)`", text):
        assert (ROOT / "services" / "api" / "app" / "data" / name).exists(), name
    for link in re.findall(r"\]\(([\w./-]+)\)", text):
        assert (page.parent / link).exists(), link
    cited = {n for group in re.findall(r"\brules? ([\d, and]+)", text) for n in group.split()}
    for number in {re.sub(r"\D", "", n) for n in cited} - {""}:
        assert re.search(rf"^### Rule {number}\.", BOOK, re.M), number
