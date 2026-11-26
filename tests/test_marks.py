"""marks.py: the two queued fixes from the 2026-11-15 audit, with tests first.

- A unit you are taking now is counted once: when its final mark reaches the totals sheet it must not also count as
  completed.
- Only the final exam is the exam: a "Mid-semester exam" or "Exam preparation quiz" is coursework.
"""
from __future__ import annotations

import openpyxl
import pytest

from pipeline_academic import marks

LW = {1: 0, 2: 2, 3: 3, 4: 4}


def totals(rows):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Unit", "cp", "Course lv", "Mark"])
    for r in rows:
        ws.append(r)
    return ws


def test_a_current_unit_on_the_totals_sheet_is_not_completed_too():
    ws = totals([["XMPL2001", 6, 2, 70], ["XMPL3001", 6, 3, 80], ["ABCD1003 Control", 6, 3, 90]])
    num, den = marks.completed_eihwam(ws, LW, current={"ABCD1003"})
    assert den == 2 * 6 + 3 * 6 and num == pytest.approx(2 * 6 * 70 + 3 * 6 * 80)
    assert marks.completed_eihwam(ws, LW)[1] == den + 3 * 6              # without the current list: all rows


@pytest.mark.parametrize("name, final", [
    ("Final exam", True), ("Final Examination", True), ("Exam", True), ("final", True),
    ("Mid-semester exam", False), ("Midterm exam", False), ("Exam preparation quiz", False),
    ("Practice exam", False), ("Mock exam", False), ("Lab exam", False), ("Quiz 1", False),
])
def test_only_the_final_exam_is_the_exam(name, final):
    assert marks.is_final_exam(name) is final


def test_a_mid_semester_exam_is_coursework():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Task", "is Hurdle", "Weight", "Mark", "Out of"])
    ws.append(["Mid-semester exam", "no", 0.2, 15, 20])
    ws.append(["Final exam", "yes", 0.6, None, 100])
    ws.append(["Quiz", "no", 0.2, 8, 10])
    u = marks.read_unit_sheet(ws, {})
    assert u["exam_weight"] == pytest.approx(0.6)
    assert u["banked"] == pytest.approx(100 * (0.2 * 0.75 + 0.2 * 0.8))
