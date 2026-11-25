"""scripts/pipeline.py, the one command a front end calls: doctor, status, and the step commands."""
from __future__ import annotations

import json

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
