"""Golden test of grade_practice.main with a fake model (REFACTOR_PLAN R4: pinned before main is split): marking a
mock attempt with the student's own note beside it. The check note, error-log lines, per-part data, the mocks counter,
the dashboard and the printed output."""
from __future__ import annotations

import os
import sys

import pytest

import world
from conftest import FIXTURES
from pipeline_academic import common, gemini, grade_practice, progress
from test_ai import PRACTICE_GOOD
from test_golden_grade_recall import pdf

UPDATE = os.environ.get("UPDATE_GOLDEN") == "1"


@pytest.fixture
def marked(unit_cfg, sandbox, monkeypatch, capsys):
    base = sandbox["onedrive"] / unit_cfg["onedrive_folder"]
    pdf(base / "canvas" / "Lectures" / "ABCD1003_Lecture_1.pdf", 4)
    att = base / "practice_q" / "mock_exam_1_attempt.pdf"
    pdf(att, 2)
    (base / "practice_q" / "mock_exam_1_attempt.txt").write_text("Sat it in 110 minutes; skipped Q2.", "utf-8")
    for p in (att, base / "practice_q" / "mock_exam_1_attempt.txt"):
        os.utime(p, (world.NOW.timestamp(), world.NOW.timestamp()))
    practice = common.unit_path(unit_cfg, "practice")
    practice.mkdir(parents=True)
    for name in ("mock_exam_1.md", "mock_exam_1_solutions.md"):
        (practice / name).write_text((FIXTURES / "share" / name).read_text("utf-8"), "utf-8")
    common.unit_path(unit_cfg, "error_log").write_text("# Log\n", "utf-8")
    progress.PAGE.parent.mkdir(parents=True, exist_ok=True)
    progress.PAGE.write_text("# P\n\n## ABCD1003 · exam x\npractice_blocks_done:: 0\nmocks_done:: 0\n", "utf-8")
    calls = []

    def fake(pdfs, prompt, texts=None, **kw):
        calls.append(texts)
        return PRACTICE_GOOD
    monkeypatch.setattr(gemini, "generate", fake)
    monkeypatch.setattr(gemini, "used_model", lambda: "fake-model")
    world.freeze(monkeypatch, common, grade_practice)
    monkeypatch.setattr(sys, "argv", ["grade_practice.py", "--unit", "ABCD1003"])
    grade_practice.main()
    return calls, world.normalise(capsys.readouterr().out)


def test_practice_check_matches_golden(marked, unit_cfg, sandbox):
    calls, printed = marked
    assert len(calls) == 1 and any("Sat it in 110 minutes" in t for t in calls[0])      # your note went along
    files = world.snapshot(common.unit_path(unit_cfg, "practice_checks"), sandbox["vault"] / "00_dashboard",
                           sandbox["state"] / "practice_check_data")
    p = common.unit_path(unit_cfg, "error_log")
    files[p.relative_to(world.SANDBOX).as_posix()] = p.read_text("utf-8")
    diffs = world.compare_golden("grade_practice", dict(files, **{"stdout.txt": printed}), UPDATE)
    assert not diffs, "\n".join(diffs[:30])
    assert "mocks_done:: 1" in progress.PAGE.read_text("utf-8")
