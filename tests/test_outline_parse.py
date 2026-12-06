"""fetch_unit_outline.parse on a synthetic outline page (REFACTOR_PLAN R4: pinned before the split)."""
from __future__ import annotations

import json
import os
from pathlib import Path

from pipeline_academic import fetch_unit_outline

HERE = Path(__file__).parent
PAGE = HERE / "fixtures" / "outline" / "unit_outline.html"
GOLDEN = HERE / "golden" / "outline" / "parsed.json"


def test_parse_matches_golden():
    got = fetch_unit_outline.parse(PAGE.read_text("utf-8"))
    text = json.dumps(got, indent=1, ensure_ascii=False) + "\n"
    if os.environ.get("UPDATE_GOLDEN") == "1":
        GOLDEN.parent.mkdir(parents=True, exist_ok=True)
        GOLDEN.write_bytes(text.encode("utf-8"))
    assert text == GOLDEN.read_bytes().decode("utf-8")
    assert [a["type"] for a in got["assessments"]] == ["Final exam", "Assignment"]
    assert [lo for lo, _ in got["learning_outcomes"]] == ["LO1", "LO2"]


def test_a_page_that_is_not_an_outline_parses_to_nothing_instead_of_crashing():
    """A unit the site doesn't know returned a page with a heading but no session line (live refresh, 2026-12-03)."""
    d = fetch_unit_outline.parse("<html><body><h1>Page not found</h1><p>Sorry.</p></body></html>")
    assert d["title"] == "Page not found" and d["session"] == "" and not d["schedule"] and not d["assessments"]
    assert fetch_unit_outline.parse("<html><body></body></html>")["title"] == ""
