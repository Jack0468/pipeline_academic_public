"""knowledge_gaps.py: what you don't know yet, per lecture, from your own attempts only."""
from __future__ import annotations

import json
import re

import pytest

from pipeline_academic import common
from pipeline_academic import knowledge_gaps as kg

SOLUTIONS = ("---\nunit: ABCD1003\ntype: mock solutions\n---\n## Question 1\nworked\n*Source: L1 p3*\n\n"
             "## Question 2\nworked\n*Source: L2 p4; L3 p9 (and Tutorial 2)*\n")
LOG = ("# Log\n\n| Date | x |\n|---|---|\n"
       "- 2099-11-10 · **L3 recall Q2** (wrong): sign <!-- recall:x:2 -->\n")
ATTEMPTS = [("recall_L1", "L1", "2099-11-01", "40%"), ("recall_L1_2", "L1", "2099-11-10", "90%"),
            ("recall_L2", "L2", "2099-11-02", "70%")]


def world(u, sandbox):
    lec = sandbox["onedrive"] / u["onedrive_folder"] / "canvas" / "Lectures"
    lec.mkdir(parents=True)
    for n in (1, 2, 3, 4):
        (lec / f"ABCD1003_Lecture_{n}.pdf").write_bytes(f"L{n}".encode())
    rc = common.unit_path(u, "recall_checks")
    rc.mkdir(parents=True)
    for name, label, date, score in ATTEMPTS:
        (rc / f"{name}.md").write_text(f"---\nlecture: {label}\nattempt_date: {date}\nscore: {score}\n---\n", "utf-8")
    practice = common.unit_path(u, "practice")
    practice.mkdir(parents=True)
    (practice / "mock_exam_1_solutions.md").write_text(SOLUTIONS, "utf-8")
    (practice / "error_log.md").write_text(LOG, "utf-8")
    data = sandbox["state"] / "practice_check_data" / u["id"]
    data.mkdir(parents=True)
    (data / "mock_1.json").write_text(json.dumps({"reference": "mock exam 1", "parts": [
        {"id": "Q1", "max": 4, "awarded": 4}, {"id": "2a", "max": 6, "awarded": 1},
        {"id": "Q2b", "max": 4, "awarded": None}]}), "utf-8")


def test_evidence_per_lecture(unit_cfg, sandbox):
    world(unit_cfg, sandbox)
    ev = kg.for_unit(unit_cfg)
    assert ev["L1"].recall == 0.9 and ev["L1"].practice == 1.0 and ev["L1"].status == "solid"   # latest recall wins
    assert ev["L2"].practice == pytest.approx(0.1) and ev["L2"].status == "gap"                  # 1 of 10 marks
    assert ev["L3"].recall is None and ev["L3"].practice == pytest.approx(0.1) and ev["L3"].errors == 1
    assert ev["L4"].status == "untested"                                                          # no evidence
    assert ev["L2"].questions == {"mock 1 Q2"}


def test_the_note_lists_gaps_first_and_stays_private(unit_cfg, sandbox, monkeypatch):
    world(unit_cfg, sandbox)
    monkeypatch.setattr("sys.argv", ["knowledge_gaps.py"])
    kg.main()
    md = common.unit_path(unit_cfg, "knowledge_gaps").read_text("utf-8")
    assert "share: never" in md and "type: knowledge gaps" in md
    table = [ln for ln in md.splitlines() if re.match(r"\| L\d", ln)]
    assert [ln.split("|")[2].strip() for ln in table] == ["gap", "gap", "untested", "solid"]
    assert "2 gap, 0 shaky, 1 untested, 1 solid." in md


def test_errors_alone_make_a_lecture_shaky():
    assert kg.Evidence("L5", errors=1).status == "shaky" and kg.Evidence("L6").status == "untested"
    assert kg.lectures_cited("*Source: L6 p1, L7a p2; L6 p4*") == ["L6", "L7a"]


def test_the_cheat_sheet_draft_gets_the_gaps(unit_cfg, sandbox):
    from pipeline_academic import build_cheatsheet
    world(unit_cfg, sandbox)
    hb = common.unit_path(unit_cfg, "handbook")
    hb.parent.mkdir(parents=True, exist_ok=True)
    hb.write_text("# Book\n", "utf-8")
    block = next(t for t in build_cheatsheet.inputs(unit_cfg) if t.startswith("KNOWLEDGE GAPS"))
    assert "- L2: gap" in block and "- L1: solid" in block and "one-line reminder" in block


def test_mocks_get_the_gaps_in_their_weak_points(unit_cfg, sandbox):
    from pipeline_academic import gen_practice_exam
    world(unit_cfg, sandbox)
    wp = gen_practice_exam.weak_points(unit_cfg)
    assert "Knowledge gaps per lecture" in wp and "- L2: gap" in wp and "- L4: untested" in wp
    assert wp.index("Knowledge gaps") < wp.index("Error log")          # ahead of the long error log


def test_no_gap_block_without_evidence(unit_cfg):
    from pipeline_academic import gen_practice_exam
    assert "Knowledge gaps" not in gen_practice_exam.weak_points(unit_cfg)
