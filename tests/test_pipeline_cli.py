"""scripts/pipeline.py, the one command a front end calls: doctor, status, and the step commands."""
from __future__ import annotations

import json

import pytest

import world
from pipeline_academic import common, pipeline


def test_doctor_says_what_to_fix(sandbox, capsys):
    checks = {c["check"]: c for c in pipeline.doctor()}
    assert checks["Python 3.10 or newer"]["status"] == "ok"
    no_unit = checks["at least one unit"]
    assert no_unit["status"] == "fail" and "config.example/units" in no_unit["fix"]
    assert checks["your vault"]["status"] == "ok"                     # the sandbox vault exists
    assert all(c["fix"] == "" for c in checks.values() if c["status"] == "ok")


def test_doctor_json_with_a_unit(unit_cfg, capsys):
    code = pipeline.main(["doctor", "--json"])
    answer = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert answer["command"] == "doctor" and code == 0 and answer["ok"]
    assert {c["check"]: c["status"] for c in answer["checks"]}["unit configs are valid"] == "ok"


def test_status_on_the_synthetic_world(sandbox, monkeypatch, capsys):
    world.freeze(monkeypatch, common)
    world.build(sandbox)
    s = pipeline.status(now=world.NOW)
    units = {u["code"]: u for u in s["units"]}
    assert units["ABCD1001"]["sat"] and "gaps" not in units["ABCD1001"]
    assert units["ABCD1003"]["days_to_exam"] == 7
    assert units["ABCD1003"]["gaps"]["untested"] == ["L1", "L2", "L3", "L4"]
    assert s["next_blocks"] == []                                      # no plan made yet


def test_steps_keep_going_after_a_failure_and_report_each(capsys):
    seen = []

    def runner(script, args):
        seen.append((script, args))
        return 1 if script == "marks" else 0

    steps = [(s, ["--unit", "ABCD1003"] if s in pipeline.UNIT_STEPS else []) for s in pipeline.REFRESH]
    res = pipeline.run_steps(steps, runner=runner, echo=False)
    assert [r["step"] for r in res] == pipeline.REFRESH and not res[0]["ok"] and all(r["ok"] for r in res[1:])
    assert ("knowledge_gaps", ["--unit", "ABCD1003"]) in seen and ("marks", []) in seen
    assert "== marks" in capsys.readouterr().err                       # progress goes to stderr in JSON mode


def test_practice_needs_a_unit(capsys):
    import pytest
    with pytest.raises(SystemExit):
        pipeline.main(["practice"])
    assert "needs --unit" in capsys.readouterr().err


def test_changed_notes_lists_what_a_run_wrote(tmp_path):
    (tmp_path / ".obsidian").mkdir()
    (tmp_path / ".obsidian" / "x.md").write_text("ui", "utf-8")
    (tmp_path / "a.md").write_text("old", "utf-8")
    before = pipeline.note_times(tmp_path)
    import os
    import time
    (tmp_path / "b.md").write_text("new", "utf-8")
    os.utime(tmp_path / "a.md", (time.time() + 5, time.time() + 5))
    assert pipeline.changed_notes(before, pipeline.note_times(tmp_path)) == ["a.md", "b.md"]
    assert ".obsidian/x.md" not in pipeline.note_times(tmp_path)


def test_the_summary_says_why_a_run_stopped_and_where_the_hand_off_is():
    steps = [("grade_recall", []), ("grade_practice", [])]
    notes = {"grade_recall": (2, ["STOPPED: hand-off written to C:/h/abc: paste the prompt into the chat"]),
             "grade_practice": (0, [])}
    res = pipeline.run_steps(steps, runner=lambda s, a: notes[s], echo=False)
    assert [r["outcome"] for r in res] == ["stopped", "done"]
    s = pipeline.summarise(res)
    assert s["outcome"] == "stopped" and s["code"] == 2 and s["handoff"] == "C:/h/abc"
    assert s["message"] == ["STOPPED: hand-off written to C:/h/abc: paste the prompt into the chat"]


def test_a_failure_without_its_own_line_still_gets_a_message():
    s = pipeline.summarise(pipeline.run_steps([("marks", [])], runner=lambda s, a: -11, echo=False))
    assert s["outcome"] == "failed" and s["code"] == 1 and "marks failed (exit -11)" in s["message"][0]


def test_failed_beats_stopped_and_all_done_is_done():
    runs = {"a": (1, ["FAIL x: boom"]), "b": (2, ["STOPPED: quota"]), "c": (0, [])}
    res = pipeline.run_steps([(k, []) for k in runs], runner=lambda s, a: runs[s], echo=False)
    assert pipeline.summarise(res)["outcome"] == "failed"
    assert pipeline.summarise(res[2:])["outcome"] == "done" and pipeline.summarise(res[2:])["message"] == []


def test_a_step_runs_as_a_module_and_its_notes_are_caught(capsys):
    """run_script uses python -m pipeline_academic, so it works without the scripts/ folder (an installed package)."""
    code, notes = pipeline.run_script("unit_inputs", ["--help"], echo=False)
    assert code == 0 and notes == []
    assert "usage" in capsys.readouterr().err.lower()


def test_doctor_reports_broken_yaml_instead_of_crashing(sandbox):
    (sandbox["config"] / "units" / "2099_x_bad.yaml").write_text("code: [unclosed\nname: x\n", "utf-8")
    rows = {c["check"]: c for c in pipeline.doctor()}
    row = rows["unit configs are valid"]
    assert row["status"] == "fail" and "2099_x_bad.yaml: not valid YAML (line" in row["fix"]


def test_doctor_names_an_unknown_backend(sandbox, monkeypatch):
    monkeypatch.setenv("GEMINI_BACKEND", "chatgpt")
    rows = {c["check"]: c for c in pipeline.doctor()}
    row = rows["AI: GEMINI_BACKEND=chatgpt"]
    assert row["status"] == "fail" and "api, agy, command, handoff" in row["fix"]


def test_doctor_explains_the_optional_settings(unit_cfg, monkeypatch):
    monkeypatch.setenv("GEMINI_BACKEND", "handoff")
    rows = {c["check"]: c for c in pipeline.doctor()}
    assert rows["your study plan settings"]["status"] == "warn"
    assert rows["marks from a results workbook"]["status"] == "warn"
    assert "same weight" in rows["marks from a results workbook"]["fix"]


@pytest.fixture
def recorder():
    """A fake step runner: records each step and answers with the code given for it (0 by default)."""
    class Rec:
        def __init__(self):
            self.seen, self.codes = [], {}

        def __call__(self, script, args):
            key = f"{script} {' '.join(args)}".strip()
            self.seen.append(key)
            return self.codes.get(key, self.codes.get(script, 0)), []
    return Rec()


def test_refresh_with_google_linked_reads_busy_times_first_and_pushes_last(recorder, monkeypatch):
    monkeypatch.setattr(pipeline, "google_linked", lambda: True)
    monkeypatch.setattr(pipeline, "uses_source", lambda kind: False)
    monkeypatch.setenv("CANVAS_TOKEN", "x")
    res = pipeline.run_refresh([], runner=recorder, echo=False)
    assert recorder.seen[0] == "gcal_sync busy" and recorder.seen[-1] == "gcal_sync push"
    assert "canvas_sync" in recorder.seen and recorder.seen.index("canvas_sync") < recorder.seen.index("marks")
    assert pipeline.summarise(res)["outcome"] == "done"


def test_an_expired_google_login_is_a_warning_and_the_push_is_skipped(recorder, monkeypatch):
    monkeypatch.setattr(pipeline, "google_linked", lambda: True)
    monkeypatch.setattr(pipeline, "uses_source", lambda kind: False)
    monkeypatch.delenv("CANVAS_TOKEN", raising=False)
    recorder.codes["gcal_sync busy"] = 1
    s = pipeline.summarise(pipeline.run_refresh([], runner=recorder, echo=False))
    assert "gcal_sync push" not in recorder.seen and "canvas_sync" not in recorder.seen
    assert s["outcome"] == "done" and "Log in again" in s["warnings"][0]       # the plan itself still ran


def test_refresh_without_optional_setup_runs_only_the_core(recorder, monkeypatch):
    monkeypatch.setattr(pipeline, "google_linked", lambda: False)
    monkeypatch.setattr(pipeline, "uses_source", lambda kind: False)
    monkeypatch.delenv("CANVAS_TOKEN", raising=False)
    recorder.codes["fetch_unit_outline"] = 1                                  # another university: no outline page
    s = pipeline.summarise(pipeline.run_refresh(["--unit", "X"], runner=recorder, echo=False))
    assert [x.split()[0] for x in recorder.seen] == ["fetch_unit_outline", *pipeline.REFRESH]
    assert s["outcome"] == "done" and "optional" in s["warnings"][0]
    recorder.codes["marks"] = 1
    assert pipeline.summarise(pipeline.run_refresh([], runner=recorder, echo=False))["outcome"] == "failed"


def test_nightly_stops_the_ai_part_at_a_quota_stop_but_still_links(recorder, monkeypatch):
    monkeypatch.setattr(pipeline, "uses_onenote_attempts", lambda: False)
    recorder.codes["grade_recall --unit AAAA1001"] = 2
    res = pipeline.run_nightly(["AAAA1001", "BBBB2002"], runner=recorder, echo=False)
    assert recorder.seen[:4] == ["gen_recall --unit AAAA1001", "lecture_examples --unit AAAA1001",
                                 "extract_handwriting --unit AAAA1001", "grade_recall --unit AAAA1001"]
    assert not any("BBBB2002" in x for x in recorder.seen)                   # the next unit waits for the reset
    assert recorder.seen[-3:] == pipeline.NIGHTLY_AFTER
    assert pipeline.summarise(res)["outcome"] == "stopped"


def test_an_optional_steps_fail_lines_are_warnings_even_when_it_exits_0():
    res = pipeline.run_steps([("fetch_unit_outline", [])], echo=False,
                             runner=lambda s, a: (0, ["FAIL ABCD1003: http://x/ABCD1003: refused"]))
    res[0]["soft"] = True
    s = pipeline.summarise(res)
    assert s["outcome"] == "done" and s["warnings"] == ["FAIL ABCD1003: http://x/ABCD1003: refused"]
