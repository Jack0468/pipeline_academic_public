"""Golden test of grade_recall.main with a fake model (REFACTOR_PLAN R4: pinned before main is split): the check
note, the error-log and notes-sheet lines, the progress tick, the dashboard and the printed output."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pymupdf
import pytest

import world
from pipeline_academic import common, gemini, grade_recall, progress

UPDATE = os.environ.get("UPDATE_GOLDEN") == "1"
REPLIES = Path(__file__).parent / "fixtures" / "replies"
RECALL = ("---\nunit: ABCD1003\ntype: recall\n---\n# L1\n\n## Free-recall prompts\n1. Final value theorem (p. 3)\n"
          "2. Root locus start (p. 5)\n3. Settling time (p. 9)\n\n## Exam-style problems\n1. x [2 marks]\n")


def pdf(path: Path, pages: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    for i in range(pages):
        doc.new_page().insert_text((72, 72), f"page {i + 1}")
    doc.save(str(path))


@pytest.fixture
def checked(unit_cfg, sandbox, monkeypatch, capsys):
    def run(replies: list[str]):
        base = sandbox["onedrive"] / unit_cfg["onedrive_folder"]
        pdf(base / "canvas" / "Lectures" / "ABCD1003_Lecture_1.pdf", 12)
        att = base / "summary_recall" / "recall_L1.pdf"
        pdf(att, 1)
        os.utime(att, (world.NOW.timestamp(), world.NOW.timestamp()))
        for key, text in (("recall", None), ("error_log", "# Log\n"), ("notes_sheet", "# Sheet\n")):
            p = common.unit_path(unit_cfg, key)
            if text is None:
                p.mkdir(parents=True, exist_ok=True)
                (p / "ABCD1003_L1.md").write_text(RECALL, "utf-8")
            else:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text, "utf-8")
        progress.PAGE.parent.mkdir(parents=True, exist_ok=True)
        progress.PAGE.write_text("# P\n\n## ABCD1003 · exam x\npractice_blocks_done:: 0\nmocks_done:: 0\n"
                                 "- [ ] L1 · [[ABCD1003_L1|recall]]\n", "utf-8")
        (sandbox["config"] / "study_plan.yaml").write_text("recall_pass: 0.6\n", "utf-8")
        calls = []

        def fake(pdfs, prompt, texts=None, **kw):
            calls.append(prompt)
            return replies[min(len(calls), len(replies)) - 1]
        monkeypatch.setattr(gemini, "generate", fake)
        monkeypatch.setattr(gemini, "used_model", lambda: "fake-model")
        world.freeze(monkeypatch, common, grade_recall)
        monkeypatch.setattr(sys, "argv", ["grade_recall.py", "--unit", "ABCD1003"])
        grade_recall.main()
        return calls, world.normalise(capsys.readouterr().out)
    return run


def snap(unit_cfg, sandbox, printed):
    files = world.snapshot(common.unit_path(unit_cfg, "recall_checks"), sandbox["vault"] / "00_dashboard")
    for key in ("error_log", "notes_sheet"):
        p = common.unit_path(unit_cfg, key)
        files[p.relative_to(world.SANDBOX).as_posix()] = world.normalise(p.read_text("utf-8"))
    return dict(files, **{"stdout.txt": printed})


def test_recall_check_matches_golden(checked, unit_cfg, sandbox):
    calls, printed = checked([(REPLIES / "grade_recall_good.md").read_text("utf-8")])
    assert len(calls) == 1
    diffs = world.compare_golden("grade_recall", snap(unit_cfg, sandbox, printed), UPDATE)
    assert not diffs, "\n".join(diffs[:30])
    assert "- [x] L1" in progress.PAGE.read_text("utf-8")          # 75% passes the 60% mark: ticked


def test_a_reply_malformed_twice_is_saved_but_not_filed(checked, unit_cfg):
    bad = (REPLIES / "grade_recall_cutoff.md").read_text("utf-8")
    calls, printed = checked([bad, bad])
    assert len(calls) == 2 and "unusable twice" in printed
    assert (common.unit_path(unit_cfg, "recall_checks") / "ABCD1003_recall_L1.md").exists()
    assert common.unit_path(unit_cfg, "error_log").read_text("utf-8") == "# Log\n"
    assert "- [ ] L1" in progress.PAGE.read_text("utf-8")
