"""Tests for assignments, two-gear assignment help, and the integrity-gated quiz checker."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

import world
from pipeline_academic import assignment_help, assignments, common, gemini, outcome, quiz_check, unit_config

NOW = datetime(2027, 4, 1, 10, 0, tzinfo=common.TZ)
AFTER_QUIZ3 = datetime(2027, 4, 5, 1, 0, tzinfo=common.TZ)

UNIT_WITH_TASKS = """code: ABCD1003
name: Example Control
session: 2099_sc2
onedrive_folder: 2099_sc2_abcd1003
vault_layout: 2
exam:
  start: 2099-11-23T13:00
  reading_min: 10
  writing_min: 120
sources:
  lectures: ["canvas/Lectures/*Lecture*.pdf"]
assignments:
  - name: Lab report 2
    due: 2027-04-10T23:59
    ai: allowed
    brief: "assignments/lab2/brief*.pdf"
    working: "assignments/lab2/working/*"
  - name: Problem set 1
    due: 2027-04-05T17:00
    ai: not allowed
  - name: Design task
    due: 2027-04-08T12:00
  - name: Old lab
    due: 2027-03-20T23:59
    ai: allowed
quizzes:
  - name: Quiz 3
    closes: 2027-04-04T23:59
    ai: not allowed
    files: "quizzes/quiz3/*"
  - name: Practice quiz 1
    closes: 2027-04-06T23:59
    ai: allowed
  - name: Quiz 4
    closes: 2027-04-07T23:59
"""

SECOND_UNIT = """code: ABCD1004
name: Example Networks
session: 2099_sc2
onedrive_folder: 2099_sc2_abcd1004
vault_layout: 2
exam:
  start: 2099-11-26T17:00
  reading_min: 10
  writing_min: 120
assignments:
  - name: Routing lab
    due: 2027-04-06T12:00
    ai: allowed
"""

HINTS_REPLY = """## Q1a
Check the sign of the feedback gain (Lecture 1, p. 9).

## Q1b
Good derivation.

## Q2
Start from the closed-loop characteristic equation (Lecture 1, p. 11).

```json
{
  "parts": [
    {"part": "Q1a", "status": "wrong", "hint": "Check feedback sign (L1 p. 9).", "check": "K = 4"},
    {"part": "Q1b", "status": "done", "hint": "", "check": ""},
    {"part": "Q2", "status": "missing", "hint": "Write characteristic polynomial.", "check": "s^2 + 3s + 2"}
  ]
}
```
"""

DRAFT_REPLY = """# Lab report 2

The measured gain is [VERIFY: 4.0] dB (Lecture 1, p. 9).

## AI-use declaration
Drafted prose from the student's working notes and flagged numerical values for verification.
"""


@pytest.fixture(autouse=True)
def prompt_templates(monkeypatch, tmp_path):
    """Supply minimal prompt files if section 4 prompts are not yet present on disk."""
    needed = {
        "assignment_hints.md": "Hints for {unit_code} {unit_name} {name} due {due} ({student}).",
        "assignment_draft.md": "Draft for {unit_code} {unit_name} {name} due {due} ({student}).",
        "quiz_check.md": "Quiz check for {unit_code} {unit_name} {name} ({student}).",
    }
    if all((common.PROMPTS / name).exists() for name in needed):
        return
    pdir = tmp_path / "prompts"
    pdir.mkdir()
    for name, text in needed.items():
        (pdir / name).write_text(text, "utf-8")
    monkeypatch.setattr(assignment_help, "PROMPTS", pdir)
    monkeypatch.setattr(quiz_check, "PROMPTS", pdir)


def _touch(path: Path, data: bytes = b"%PDF-1.4 fake") -> Path:
    """Create parent directories and write bytes to a synthetic coursework file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


@pytest.fixture
def task_unit(sandbox, monkeypatch) -> dict:
    """Write a unit config with assignments and quizzes plus coursework files into the sandbox."""
    (sandbox["config"] / "units" / "2099_sc2_abcd1003.yaml").write_text(UNIT_WITH_TASKS, "utf-8")
    base = sandbox["onedrive"] / "2099_sc2_abcd1003"
    _touch(base / "canvas" / "Lectures" / "ABCD1003_Lecture_1.pdf", b"%PDF L1")
    _touch(base / "assignments" / "lab2" / "brief_2027.pdf", b"%PDF brief")
    _touch(base / "assignments" / "lab2" / "working" / "attempt.pdf", b"%PDF working")
    _touch(base / "assignments" / "problem_set_1" / "working" / "ps1.pdf", b"%PDF ps1")
    _touch(base / "quizzes" / "quiz3" / "q3_shot.png", b"PNG quiz3")
    _touch(base / "quizzes" / "practice_quiz_1" / "pq1.pdf", b"%PDF pq1")
    _touch(base / "quizzes" / "quiz_4" / "q4.png", b"PNG quiz4")
    monkeypatch.setattr(gemini, "used_model", lambda: "fake-model")
    return common.load_units(["ABCD1003"])[0]


@pytest.mark.parametrize("raw, want", [
    ("Lab report 2", "lab_report_2"),
    ("Quiz 3", "quiz_3"),
    ("  Final: Part A/B! ", "final_part_a_b"),
])
def test_slugify(raw, want):
    assert assignments.slugify(raw) == want


def test_load_defaults_days_left_and_open_assignments_sorting(task_unit, sandbox):
    # Base unit_cfg without assignments/quizzes still loads cleanly.
    assert assignments.load(task_unit, now=NOW)
    items = {a["slug"]: a for a in assignments.load(task_unit, now=NOW)}
    assert items["lab_report_2"]["days_left"] == 9
    assert items["lab_report_2"]["due"].tzinfo == common.TZ
    assert items["lab_report_2"]["gear"] == 1
    assert items["lab_report_2"]["gear2_since"] is None
    assert len(items["lab_report_2"]["brief"]) == 1
    assert len(items["lab_report_2"]["working"]) == 1
    assert items["design_task"]["ai"] == "unknown"
    assert items["old_lab"]["days_left"] < 0

    (sandbox["config"] / "units" / "2099_sc2_abcd1004.yaml").write_text(SECOND_UNIT, "utf-8")
    open_list = assignments.open_assignments(common.load_units(), now=NOW)
    assert [(a["unit"], a["slug"]) for a in open_list] == [
        ("ABCD1003", "problem_set_1"),
        ("ABCD1004", "routing_lab"),
        ("ABCD1003", "design_task"),
        ("ABCD1003", "lab_report_2"),
    ]


def test_unit_config_schema_validates_assignments_and_quizzes(unit_cfg):
    bad = {
        "code": "ABCD1003",
        "name": "Example",
        "onedrive_folder": "f",
        "exam": {"start": "2099-11-23T13:00", "reading_min": 10, "writing_min": 120},
        "assignments": [{"name": "A1", "due": "not-a-date", "ai": "maybe"}],
        "quizzes": [{"name": "Q1", "closes": "bad-date", "ai": "nope"}],
    }
    probs = unit_config.problems(bad)
    assert any("assignments[0].due" in p for p in probs)
    assert any("quizzes[0].closes" in p for p in probs)
    assert len(probs) >= 4
    assert assignments.load(unit_cfg, now=NOW) == []
    assert assignments.load_quizzes(unit_cfg, now=NOW) == []


def test_gear2_refused_for_not_allowed_and_unknown_and_accepted_for_allowed(task_unit, sandbox, capsys):
    with pytest.raises(assignments.GearRefused, match="don't allow AI"):
        assignments.set_gear(task_unit, "problem_set_1", 2, now=NOW)
    with pytest.raises(assignments.GearRefused, match="ai: allowed"):
        assignments.set_gear(task_unit, "design_task", 2, now=NOW)

    msg = assignments.set_gear(task_unit, "lab_report_2", 2, now=NOW)
    assert "gear 2" in msg.lower()
    state = json.loads((sandbox["state"] / "assignments.json").read_text("utf-8"))
    assert state["ABCD1003:lab_report_2"] == {"gear": 2, "since": NOW.isoformat(timespec="seconds")}

    loaded = assignments.find_assignment(task_unit, "lab_report_2", now=NOW)
    assert loaded is not None and loaded["gear"] == 2 and loaded["gear2_since"] == NOW.isoformat(timespec="seconds")

    assert assignments.main(["--unit", "ABCD1003", "--list"]) == outcome.DONE
    listed = capsys.readouterr().out
    assert "Lab report 2" in listed and "gear 2" in listed

    assert assignments.main(["--unit", "ABCD1003", "--assignment", "problem_set_1", "--gear", "2"]) == outcome.FAILED
    assert "don't allow AI" in capsys.readouterr().out

    assignments.set_gear(task_unit, "lab_report_2", 1, now=NOW)
    back = assignments.find_assignment(task_unit, "lab_report_2", now=NOW)
    assert back is not None and back["gear"] == 1 and back["gear2_since"] is None


def test_gear1_writes_hints_and_appends_wrong_parts_once(task_unit, monkeypatch):
    world.freeze(monkeypatch, common, assignments, assignment_help, now=NOW)
    calls = []

    def fake(pdfs, prompt, texts=None, **kw):
        calls.append((pdfs, prompt, texts))
        return HINTS_REPLY

    monkeypatch.setattr(gemini, "generate", fake)
    assert assignment_help.main(["--unit", "ABCD1003", "--assignment", "lab_report_2"]) == outcome.DONE
    assert len(calls) == 1
    assert {p.name for p in calls[0][0]} == {"brief_2027.pdf", "attempt.pdf", "ABCD1003_Lecture_1.pdf"}

    hints = common.vault_unit_dir(task_unit) / "assignments" / "lab_report_2_hints.md"
    text = hints.read_text("utf-8")
    assert "type: assignment hints" in text and "gear: 1" in text and "share: never" in text
    assert "model: fake-model" in text

    err_log = common.unit_path(task_unit, "error_log")
    log_text = err_log.read_text("utf-8")
    assert "<!-- assignment:lab_report_2:Q1a -->" in log_text
    assert "assignment:lab_report_2:Q1b" not in log_text
    assert "assignment:lab_report_2:Q2" not in log_text

    # Second run must not duplicate the error-log entry.
    assert assignment_help.main(["--unit", "ABCD1003", "--assignment", "lab_report_2"]) == outcome.DONE
    assert err_log.read_text("utf-8").count("<!-- assignment:lab_report_2:Q1a -->") == 1


def test_gear1_no_working_fails_without_ai(task_unit, monkeypatch, capsys):
    world.freeze(monkeypatch, common, assignments, assignment_help, now=NOW)
    # no_ai_calls fixture ensures any AI call fails the test.
    code = assignment_help.main(["--unit", "ABCD1003", "--assignment", "design_task"])
    out = capsys.readouterr().out
    assert code == outcome.FAILED
    assert "FAIL" in out and "design_task" in out


def test_gear2_refused_in_gear1_and_writes_draft_and_declaration_when_allowed(task_unit, sandbox, monkeypatch, capsys):
    world.freeze(monkeypatch, common, assignments, assignment_help, now=NOW)
    # Still gear 1: requesting gear 2 must fail without calling AI.
    code = assignment_help.main(["--unit", "ABCD1003", "--assignment", "lab_report_2", "--gear", "2"])
    assert code == outcome.FAILED
    assert "FAIL" in capsys.readouterr().out

    # Even if state were forced to gear 2 for a not-allowed assignment, gear 2 must refuse without calling AI.
    (sandbox["state"] / "assignments.json").write_text(
        json.dumps({"ABCD1003:problem_set_1": {"gear": 2, "since": NOW.isoformat(timespec="seconds")}}), "utf-8"
    )
    assert assignment_help.main(["--unit", "ABCD1003", "--assignment", "problem_set_1"]) == outcome.FAILED
    assert "FAIL" in capsys.readouterr().out

    # Switch allowed assignment to gear 2 and run.
    assignments.set_gear(task_unit, "lab_report_2", 2, now=NOW)
    calls = []

    def fake(pdfs, prompt, texts=None, **kw):
        calls.append(prompt)
        return DRAFT_REPLY

    monkeypatch.setattr(gemini, "generate", fake)
    assert assignment_help.main(["--unit", "ABCD1003", "--assignment", "lab_report_2"]) == outcome.DONE
    assert len(calls) == 1

    folder = common.vault_unit_dir(task_unit) / "assignments"
    draft = (folder / "lab_report_2_draft.md").read_text("utf-8")
    decl = (folder / "lab_report_2_ai_declaration.md").read_text("utf-8")
    assert "[VERIFY: 4.0]" in draft and "gear: 2" in draft
    assert NOW.isoformat(timespec="seconds") in decl and "review" in decl.lower() and "own" in decl.lower()


def test_quiz_check_integrity_gate_and_ai_assisted(task_unit, monkeypatch, capsys):
    world.freeze(monkeypatch, common, assignments, quiz_check, now=NOW)
    # Open quiz with ai: not allowed -> refused before any AI call.
    code = quiz_check.main(["--unit", "ABCD1003", "--quiz", "quiz_3"])
    out = capsys.readouterr().out
    assert code == outcome.FAILED
    assert "this quiz is still open and its rules don't allow AI" in out
    assert "academic misconduct" in out

    # Open quiz with default ai: unknown -> also refused before any AI call.
    assert quiz_check.main(["--unit", "ABCD1003", "--quiz", "quiz_4"]) == outcome.FAILED

    # Open quiz with ai: allowed -> runs and marks ai_assisted: true.
    calls = []
    monkeypatch.setattr(
        gemini, "generate", lambda pdfs, prompt, texts=None, **kw: (calls.append(pdfs), "Q1: right.")[1]
    )
    assert quiz_check.main(["--unit", "ABCD1003", "--quiz", "practice_quiz_1"]) == outcome.DONE
    assert len(calls) == 1
    open_note = (common.vault_unit_dir(task_unit) / "quizzes" / "practice_quiz_1_check.md").read_text("utf-8")
    assert "type: quiz check" in open_note and "ai_assisted: true" in open_note and "share: never" in open_note

    # After quiz_3 closes -> runs and marks ai_assisted: false.
    world.freeze(monkeypatch, common, assignments, quiz_check, now=AFTER_QUIZ3)
    assert quiz_check.main(["--unit", "ABCD1003", "--quiz", "quiz_3"]) == outcome.DONE
    closed_note = (common.vault_unit_dir(task_unit) / "quizzes" / "quiz_3_check.md").read_text("utf-8")
    assert "type: quiz check" in closed_note and "ai_assisted: false" in closed_note and "share: never" in closed_note


def test_quota_stop_returns_stopped(task_unit, monkeypatch, capsys):
    world.freeze(monkeypatch, common, assignments, assignment_help, quiz_check, now=NOW)
    calls = []

    def quota(*a, **kw):
        calls.append(1)
        raise gemini.DailyQuotaExhausted(None)

    monkeypatch.setattr(gemini, "generate", quota)
    assert assignment_help.main(["--unit", "ABCD1003", "--assignment", "lab_report_2"]) == outcome.STOPPED
    assert "STOPPED:" in capsys.readouterr().out and len(calls) == 1

    assert quiz_check.main(["--unit", "ABCD1003", "--quiz", "practice_quiz_1"]) == outcome.STOPPED
    assert "STOPPED:" in capsys.readouterr().out and len(calls) == 2


def test_status_and_the_commands_reach_assignments_and_quizzes(task_unit, sandbox, capsys):
    """The panel's Assignment help mode reads these from status and runs them through pipeline.py."""

    from pipeline_academic import pipeline
    st = pipeline.status()
    row = next(u for u in st["units"] if u["code"] == "ABCD1003")
    assert {"slug", "due", "ai", "gear"} <= set(row["assignments"][0]) if row["assignments"] else True
    assert all("check_now" in q for q in row["quizzes"])
    for q in row["quizzes"]:
        assert q["check_now"] == (not q["open"] or q["ai"] == "allowed")
    with pytest.raises(SystemExit):
        pipeline.main(["gear", "--unit", "ABCD1003"])                    # no --assignment
    with pytest.raises(SystemExit):
        pipeline.main(["quiz", "--unit", "ABCD1003"])                    # no --quiz
    capsys.readouterr()


def test_gear1_refused_without_ai_and_says_why(task_unit, monkeypatch, capsys):
    """Hints on assessed work are still AI use: gear 1 runs only where the assignment's rules allow AI
    (docs/PLAN_MODES.md section 3)."""
    world.freeze(monkeypatch, common, assignments, assignment_help, now=NOW)
    monkeypatch.setattr(gemini, "generate", lambda *a, **k: pytest.fail("no AI call when the rules forbid AI"))
    assert assignment_help.main(["--unit", "ABCD1003", "--assignment", "problem_set_1"]) == outcome.FAILED
    out = capsys.readouterr().out
    assert "don't allow AI" in out and "academic misconduct" in out
