"""ingest_intel.py end to end with a fake model, plus the intel blocks that mocks and the handbook get.

Ported from the scratch suite (test_intel). No AI calls.
"""
from __future__ import annotations

import re
import sys

import pytest

from pipeline_academic import common, gemini, ingest_intel

UID = "2026_sc2_abcd1002"

REPLY = """# Title the model added
## Bottom line
- Q2 was a queueing-delay calculation (likely)
## Sources
| # | File | Kind | Exam it describes | Independent of | Trust | Why |
|---|---|---|---|---|---|---|
| 1 | post.png | first-hand | 2023 | - | medium | sat it |
## The paper as described
### Question 2
queueing
## Claims
| Claim | About | Items | Independent sources | Confidence | Official information |
|---|---|---|---|---|---|
| Q2 queueing | topic | #1, #2 | 2 | strong | not covered |
| Open book | conditions | #1 | 1 | likely | agrees |
## What it means for study
- **Drill until automatic:** queueing delay
## Conflicts with official information
None found.
## Suggested config notes (not applied)
format: three questions
## Open questions
- Which slides did Q2 need?
## Transcripts
### #1 post.png
text
"""


@pytest.fixture
def unit(sandbox):
    u = {"id": UID, "code": "ABCD1002", "name": "Example Networks", "onedrive_folder": UID, "sources": {},
         "exam": {"conditions": "OPEN book", "materials": ["Calculator"], "reading_min": 10, "writing_min": 120,
                  "total_marks": 100, "format": "", "scope": ""}}
    folder = sandbox["onedrive"] / UID / "exam_info_research"
    folder.mkdir(parents=True)
    (folder / "post.png").write_bytes(b"\x89PNG fake")
    (folder / "friend.md").write_text("A classmate (sat it 2025): Q2 was queueing delay.", "utf-8")
    (folder / "page.docx").write_bytes(b"PK")
    (folder / "desktop.ini").write_text("x", "utf-8")
    hub = sandbox["vault"] / "units" / UID
    (hub / "recall").mkdir(parents=True)
    (hub / "_unit.md").write_text("# ABCD1002\n\n## Working files\n- [[x|Notes sheet]]\n", "utf-8")
    (hub / "recall" / "ABCD1002_L8.md").write_text(
        "# L8\n## Notes-sheet candidates\n- delay = (L/R)/(1-p) ([p. 12](file:///x.pdf#page=12))\n"
        "## Common traps\n- x\n", "utf-8")
    return u


def test_items_and_lecture_formulas(unit):
    attach, text, skipped = ingest_intel.items(unit)
    assert [p.name for p in attach] == ["post.png"]               # images are attachments (default glob)
    assert [p.name for p in text] == ["friend.md"]
    assert [p.name for p in skipped] == ["page.docx"]             # reported; desktop.ini ignored
    listing, blocks = ingest_intel.item_list(attach, text)
    assert "#1 `post.png`" in listing and "#2 `friend.md`" in listing
    assert gemini.context_name(blocks[0], set()) == "intel_item.md"
    lf = ingest_intel.lecture_formulas(unit)
    assert "delay = (L/R)/(1-p) (p. 12)" in lf and "Common traps" not in lf


def test_ingest_end_to_end(unit, sandbox, monkeypatch):
    calls = []

    def fake(pdfs, prompt, texts=None, **kw):
        calls.append((pdfs, prompt, texts))
        return REPLY if len(calls) > 1 else "no sections here"   # the first reply is unusable: asked again

    monkeypatch.setattr(gemini, "generate", fake)
    monkeypatch.setattr(gemini, "used_model", lambda: "fake")
    monkeypatch.setattr(sys, "argv", ["ingest_intel.py"])
    monkeypatch.setattr(ingest_intel, "work_units", lambda only=None, allow_sat=False: [unit])
    ingest_intel.main()

    hub = sandbox["vault"] / "units" / UID
    note = hub / "exam_intel.md"
    assert len(calls) == 2 and note.exists()
    md = note.read_text("utf-8")
    assert "share: never" in md and "Title the model added" not in md
    assert not re.search(r"\{(unit_code|items|scope|format|total_marks)\}", calls[0][1])
    assert any(t.startswith("LECTURE FORMULAS") for t in calls[0][2])
    assert "exam_intel" in (hub / "_unit.md").read_text("utf-8")
    assert list((sandbox["state"] / "exam_intel" / UID).glob("reply_*.md"))

    calls.clear()
    ingest_intel.main()
    assert not calls                                               # unchanged items: no AI call on re-run
    ingest_intel.link_from_hub(unit)
    assert (hub / "_unit.md").read_text("utf-8").count("exam_intel") == 1

    mock = common.intel_block(unit, "mock")
    hb = common.intel_block(unit, "handbook")
    assert mock.startswith("EXAM INTEL") and "Never copy a described past question" in mock
    assert "Suggested config notes" not in mock and "Items on file" not in mock and "file:///" not in mock
    assert "Drill until automatic" in hb and "never drop" in hb.lower()
    assert gemini.context_name(mock, set()) == "exam_intel.md"
    assert common.intel_block({"id": "nope"}, "mock") == ""
