"""Honest outcomes (review 2026-12-02): an AI command's exit code says what happened, so pipeline.py --json and the
panel can tell the student. 0 done, 1 failed (each failure one FAIL line, the next attempt still runs), 2 stopped
(quota or a waiting hand-off)."""
from __future__ import annotations

import sys
from pathlib import Path

import pymupdf
import pytest

import world
from pipeline_academic import common, gemini, grade_recall, outcome, progress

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
def two_attempts(unit_cfg, sandbox, monkeypatch):
    """A fresh vault (no dashboard folder, no error log: a check before the first refresh) with two attempts."""
    base = sandbox["onedrive"] / unit_cfg["onedrive_folder"]
    pdf(base / "canvas" / "Lectures" / "ABCD1003_Lecture_1.pdf", 12)
    for name in ("recall_L1.pdf", "recall_L1_2.pdf"):
        pdf(base / "summary_recall" / name, 1)
    rec = common.unit_path(unit_cfg, "recall")
    rec.mkdir(parents=True, exist_ok=True)
    (rec / "ABCD1003_L1.md").write_text(RECALL, "utf-8")
    (sandbox["config"] / "study_plan.yaml").write_text("recall_pass: 0.6\n", "utf-8")
    monkeypatch.setattr(gemini, "used_model", lambda: "fake-model")
    monkeypatch.setattr(sys, "argv", ["grade_recall.py", "--unit", "ABCD1003"])
    world.freeze(monkeypatch, common, grade_recall)

    def run(behaviours):
        calls = []

        def fake(pdfs, prompt, texts=None, **kw):
            calls.append(pdfs[0].name)
            b = behaviours[min(len(calls), len(behaviours)) - 1]
            if isinstance(b, BaseException):
                raise b
            return b
        monkeypatch.setattr(gemini, "generate", fake)
        return grade_recall.main(), calls
    return run


GOOD = (REPLIES / "grade_recall_good.md").read_text("utf-8")


def test_a_failed_attempt_is_one_line_and_the_next_still_runs(two_attempts, unit_cfg, sandbox, capsys):
    code, calls = two_attempts([RuntimeError("agent crashed")] * 3 + [GOOD])   # 3 tries, then the next attempt
    out = capsys.readouterr().out
    assert code == outcome.FAILED
    assert "FAIL ABCD1003 recall_L1.pdf: agent crashed" in out and "Traceback" not in out
    assert calls[-1] == "recall_L1_2.pdf"                                  # the second attempt was still checked
    assert (common.unit_path(unit_cfg, "recall_checks") / "ABCD1003_recall_L1_2.md").exists()
    assert (sandbox["vault"] / "00_dashboard" / "recall_checks.md").exists()   # the folder was created
    assert "recall:recall_L1_2:" in common.unit_path(unit_cfg, "error_log").read_text("utf-8")
    assert "agent crashed" in (sandbox["state"] / "logs" / "errors.log").read_text("utf-8")


def test_a_quota_stop_is_reported_as_stopped(two_attempts, capsys):
    code, calls = two_attempts([gemini.DailyQuotaExhausted(None)])
    assert code == outcome.STOPPED and len(calls) == 1                     # the second attempt waits for the reset
    assert "STOPPED:" in capsys.readouterr().out


def test_all_done_is_done(two_attempts):
    code, calls = two_attempts([GOOD])
    assert code == outcome.DONE and len(calls) == 2


@pytest.mark.parametrize("codes, want", [([], outcome.DONE), ([0, 0], outcome.DONE), ([0, 2], outcome.STOPPED),
                                         ([2, 1], outcome.FAILED), ([0, -11], outcome.FAILED)])
def test_the_worst_outcome_wins(codes, want):
    assert outcome.worst(codes) == want


def test_progress_page_is_untouched_by_a_failure(two_attempts):
    two_attempts([RuntimeError("x")] * 6)
    assert not progress.PAGE.exists()


def test_grade_practice_on_a_fresh_vault_and_its_outcomes(unit_cfg, sandbox, monkeypatch, capsys):
    """No error log and no dashboard folder yet; a failure is one line and the exit code says so."""
    from conftest import FIXTURES
    from pipeline_academic import grade_practice
    from test_ai import PRACTICE_GOOD
    base = sandbox["onedrive"] / unit_cfg["onedrive_folder"]
    pdf(base / "canvas" / "Lectures" / "ABCD1003_Lecture_1.pdf", 4)
    pdf(base / "practice_q" / "mock_exam_1_attempt.pdf", 2)
    practice = common.unit_path(unit_cfg, "practice")
    practice.mkdir(parents=True)
    for name in ("mock_exam_1.md", "mock_exam_1_solutions.md"):
        (practice / name).write_text((FIXTURES / "share" / name).read_text("utf-8"), "utf-8")
    monkeypatch.setattr(gemini, "used_model", lambda: "fake-model")
    monkeypatch.setattr(sys, "argv", ["grade_practice.py", "--unit", "ABCD1003"])
    world.freeze(monkeypatch, common, grade_practice)

    def crash(*a, **k):
        raise RuntimeError("agent crashed")
    monkeypatch.setattr(gemini, "generate", crash)
    assert grade_practice.main() == outcome.FAILED
    assert "FAIL ABCD1003 mock_exam_1_attempt.pdf: agent crashed" in capsys.readouterr().out
    monkeypatch.setattr(gemini, "generate", lambda *a, **k: PRACTICE_GOOD)
    assert grade_practice.main() == outcome.DONE
    assert "practice:mock_exam_1_attempt:" in common.unit_path(unit_cfg, "error_log").read_text("utf-8")
    assert (sandbox["vault"] / "00_dashboard" / "practice_checks.md").exists()


def test_gen_practice_exam_outcomes(unit_cfg, sandbox, monkeypatch, capsys):
    """Recall files for lectures whose slides are missing is a critical input problem: FAILED, with the reason. A
    quota stop mid-mock: STOPPED."""
    from pipeline_academic import gen_practice_exam, mock_log
    monkeypatch.setattr(gemini, "used_model", lambda: "fake-model")
    monkeypatch.setattr(mock_log, "LOGS", sandbox["state"] / "mock_logs")
    monkeypatch.setattr(sys, "argv", ["gen_practice_exam.py", "--unit", "ABCD1003"])
    world.freeze(monkeypatch, common, gen_practice_exam, mock_log)
    rec = common.unit_path(unit_cfg, "recall")
    rec.mkdir(parents=True, exist_ok=True)
    for n in (1, 2):
        (rec / f"ABCD1003_L{n}.md").write_text(RECALL, "utf-8")
    assert gen_practice_exam.main() == outcome.FAILED
    assert "fix the input problem above first" in capsys.readouterr().out
    lec = sandbox["onedrive"] / unit_cfg["onedrive_folder"] / "canvas" / "Lectures"
    for n in (1, 2):
        pdf(lec / f"ABCD1003_Lecture_{n}.pdf", 2)

    def quota(*a, **k):
        raise gemini.DailyQuotaExhausted(None)
    monkeypatch.setattr(gemini, "generate", quota)
    assert gen_practice_exam.main() == outcome.STOPPED
    assert "STOPPED:" in capsys.readouterr().out
