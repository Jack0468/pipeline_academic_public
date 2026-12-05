"""A new student's first refresh (engineering review, 2026-12-02): the smallest unit config the schema accepts, no
results workbook, no targets, an empty vault. Every zero-AI step must finish; none may crash on a field the student
was allowed to leave out."""
from __future__ import annotations

from datetime import date, timedelta

import pymupdf
import pytest

from pipeline_academic import pipeline

# The steps run as real subprocesses on the real clock, so the exam is a few weeks away (a far-off exam would make
# the planner schedule every day until then).
EXAM = (date.today() + timedelta(days=21)).isoformat()
MINIMAL = f"""code: WXYZ2001
name: Introductory Biology
onedrive_folder: wxyz2001
exam:
  start: {EXAM}T09:00
  reading_min: 10
  writing_min: 120
"""


@pytest.fixture
def fresh(sandbox):
    (sandbox["config"] / "units" / "2099_s1_wxyz2001.yaml").write_text(MINIMAL, "utf-8")
    lec = sandbox["onedrive"] / "wxyz2001" / "lectures"
    lec.mkdir(parents=True)
    for n in (1, 2):
        doc = pymupdf.open()
        doc.new_page().insert_text((72, 72), f"Lecture {n}: cells")
        doc.save(str(lec / f"Lecture {n}.pdf"))
    return sandbox


def test_every_refresh_step_finishes_on_a_minimal_config(fresh, capsys):
    steps = [(s, []) for s in pipeline.REFRESH]
    res = pipeline.run_steps(steps, echo=False)
    err = capsys.readouterr().err
    failed = [r["step"] for r in res if r["code"] != 0]
    assert not failed, f"steps failed on a minimal config: {failed}\n{err[-3000:]}"
    assert "Traceback" not in err, err[-3000:]


def test_doctor_and_status_work_on_a_minimal_config(fresh):
    checks = {c["check"]: c["status"] for c in pipeline.doctor()}
    assert checks["unit configs are valid"] == "ok"
    st = pipeline.status()
    assert [u["code"] for u in st["units"]] == ["WXYZ2001"]


def test_the_example_study_plan_is_the_default():
    """config.example/study_plan.yaml documents the defaults: the two must not drift."""
    from pathlib import Path

    from pipeline_academic import common
    example = common.load_yaml(Path(__file__).parents[1] / "config.example" / "study_plan.yaml")
    example["start_date"] = common.STUDY_PLAN_DEFAULTS["start_date"]     # the example shows a real date
    assert example == common.STUDY_PLAN_DEFAULTS


def test_an_existing_study_plan_keeps_its_own_choices(sandbox):
    """Only the keys the planner can't run without are filled in: a file without a review block gets none."""
    from pipeline_academic import common
    (sandbox["config"] / "study_plan.yaml").write_text('blocks:\n  - ["10:00", "11:00"]\n', "utf-8")
    cfg = common.study_plan_settings()
    assert cfg["blocks"] == [["10:00", "11:00"]] and "review_block" not in cfg
    assert cfg["phases"] == common.STUDY_PLAN_DEFAULTS["phases"]
    (sandbox["config"] / "study_plan.yaml").unlink()
    assert common.study_plan_settings() == common.STUDY_PLAN_DEFAULTS


def test_marks_without_a_workbook_weights_the_units_equally(fresh, monkeypatch, capsys):
    import json
    import sys

    from pipeline_academic import marks
    monkeypatch.setattr(sys, "argv", ["marks.py"])
    marks.main()
    assert "marks are optional" in capsys.readouterr().out
    data = json.loads((fresh["state"] / "marks.json").read_text("utf-8"))
    assert data["units"]["WXYZ2001"]["leverage"] == 1.0 and data["units"]["WXYZ2001"]["no_results"]
    assert "No results workbook is set up" in (fresh["vault"] / "00_dashboard" / "marks.md").read_text("utf-8")


def test_optional_fields_get_their_defaults(fresh):
    from pipeline_academic import common
    u = common.load_units()[0]
    assert u["exam"]["materials"] == [] and u["exam"]["conditions"] == "" and u["confidence"] == 3
    from pipeline_academic import scaffold_vault
    assert scaffold_vault.exam_rules(u["exam"]) == ""
    assert "seat" not in scaffold_vault.exam_line(u["exam"])


def test_refresh_marks_rewrites_the_marks_page_with_its_buttons(fresh, capsys):
    """The marks page's own buttons (Refresh marks; Refresh marks and re-plan) run pipeline.py refresh-marks."""
    import json
    assert pipeline.main(["refresh-marks", "--json"]) == 0
    answer = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert answer["outcome"] == "done" and [s["step"] for s in answer["steps"]] == ["marks"]
    page = (fresh["vault"] / "00_dashboard" / "marks.md").read_text("utf-8")
    assert "```study-loop\nbuttons: refresh-marks, refresh\n```" in page
