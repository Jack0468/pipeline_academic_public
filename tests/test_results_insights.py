"""results_insights.py on a made-up results sheet: kinds, coursework against exams, AI-assisted work apart, privacy."""
from __future__ import annotations

import openpyxl
import pytest

from pipeline_academic import results_insights as ri


def workbook(path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "TOTAL-MARKS"
    ws.append(["Unit", "cp", "Course lv", "Mark"])
    for row in (["XMPL2001", 6, 2, 70], ["XMPL2002", 6, 2, 80], ["XMPL3001", 6, 3, 60]):
        ws.append(row)
    sheets = {
        "2025-sc1-xmpl2001": [("Quiz 1", 0.1, 9, 10), ("Lab report", 0.3, 24, 30), ("Final exam", 0.6, 60, 100)],
        "2025-sc1-xmpl2002": [("Assignment 1", 0.5, 45, 50), ("Project", 0.5, 70, 100)],          # no final exam
        "2025-sc2-xmpl3001": [("Mid-semester exam", 0.2, 12, 20), ("Final Exam", 0.8, 50, 100),
                              ("Quiz 2", 0.0, 10, 10), ("Not marked yet", 0.1, None, 10)],
    }
    for name, rows in sheets.items():
        s = wb.create_sheet(name)
        s.append(["notes"])
        s.append(["Task", "is Hurdle", "Weight", "Mark", "Out of"])
        for task, w, mark, of in rows:
            s.append([task, "no", w, mark, of])
    wb.save(path)


@pytest.fixture
def report(sandbox, monkeypatch, capsys):
    workbook(sandbox["onedrive"] / "results.xlsx")
    (sandbox["config"] / "targets.yaml").write_text(
        'results_xlsx: "${ONEDRIVE_COURSEWORK}/results.xlsx"\nresults_total_sheet: TOTAL-MARKS\n', "utf-8")
    (sandbox["config"] / "analysis.yaml").write_text("ai_assisted:\n  XMPL3001: [Quiz 2]\n", "utf-8")
    monkeypatch.setattr(ri, "PRIVATE_DIR", sandbox["private"])
    ri.main()
    return (sandbox["private"] / "results_insights.md").read_text("utf-8"), capsys.readouterr().out


def test_kinds_of_task():
    assert [ri.kind_of(n) for n in ("Final exam", "Mid-semester exam", "Quiz 3", "Lab 2", "Tutorial participation",
                                    "Group presentation", "Assignment 1", "Design report", "Attendance")] == [
        "final exam", "mid-semester test", "quiz", "lab", "tutorial", "presentation", "assignment or project",
        "assignment or project", "other"]


def test_the_report(report):
    md, _ = report
    assert "share: never" in md
    assert "| final exam | 55% (n 2, 50%-60%) |" in md                  # 60% and 50%
    assert "| quiz | 90% (n 1) |" in md                                  # Quiz 2 is AI-assisted: apart
    assert "coursework was higher in 2 of 2 unit(s)" in md
    assert "- with a final exam: 65% (n 2, 60%-70%)" in md and "- without one: 80% (n 1)" in md
    assert "- XMPL3001 Quiz 2 (quiz)" in md


def test_the_console_shows_counts_never_marks(report):
    _, out = report
    assert "3 unit(s), 7 marked task(s), 1 AI-assisted apart" in out
    assert "%" not in out
