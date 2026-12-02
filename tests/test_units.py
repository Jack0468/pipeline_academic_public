"""Unit-level rules: sat units are frozen, exam plans are summarised but never overwritten, worked-example checks.

Ported from the scratch suite (test_frozen_units, test_unit_plans, test_worked_examples).
"""
from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import pytest

from pipeline_academic import common, plan_study, scaffold_vault
from pipeline_academic import worked_examples as w

SCRIPTS = Path(__file__).parents[1] / "scripts"
PKG = Path(__file__).parents[1] / "src" / "pipeline_academic"
NOW = datetime.now(common.TZ)


def mk(code: str, start: datetime, uid: str | None = None) -> dict:
    return {"code": code, "id": uid or code.lower(), "exam": {"start_dt": start, "reading_min": 10, "writing_min": 120}}


# --- the freeze ------------------------------------------------------------------------------------------------

def test_exam_over_only_after_reading_and_writing_time():
    assert common.exam_over(mk("SATD1000", NOW - timedelta(days=1)))
    assert not common.exam_over(mk("NOWW2000", NOW - timedelta(minutes=30)))     # still writing
    assert not common.exam_over(mk("NEXT3000", NOW + timedelta(days=2)))


def test_sat_units_are_skipped_unless_allowed(monkeypatch):
    units = [mk("SATD1000", NOW - timedelta(days=1)), mk("NOWW2000", NOW - timedelta(minutes=30)),
             mk("NEXT3000", NOW + timedelta(days=2))]
    monkeypatch.setattr(common, "load_units", lambda only=None: units)
    assert [u["code"] for u in common.work_units()] == ["NOWW2000", "NEXT3000"]
    assert [u["code"] for u in common.work_units(allow_sat=True)] == ["SATD1000", "NOWW2000", "NEXT3000"]


WRITERS = ("gen_recall", "extract_handwriting", "build_handbook", "canvas_sync", "gen_practice_exam", "ingest_intel",
           "pace_recall", "link_slides", "convert_reference", "svg_notes_to_pdf", "export_onenote", "grade_recall",
           "grade_practice", "fetch_unit_outline", "worked_examples")


@pytest.mark.parametrize("name", WRITERS)
def test_content_writers_use_the_freeze(name):
    src = (PKG / f"{name}.py").read_text("utf-8")
    assert "work_units(" in src and "--allow-sat" in src
    assert "load_units(args.unit)" not in src and "load_units(a.unit)" not in src


def test_refresh_never_builds_handbooks():
    assert "build_handbook.py --pdf" not in (SCRIPTS / "refresh.ps1").read_text("utf-8")


# --- exam plans --------------------------------------------------------------------------------------------------

def test_unit_plan_summary_goes_to_the_study_plan(sandbox):
    a = mk("AAAA1000", NOW + timedelta(days=2), "u_a")
    b = mk("BBBB2000", NOW + timedelta(days=5), "u_b")
    c = mk("SATD3000", NOW - timedelta(days=1), "u_sat")
    d = sandbox["vault"] / "units" / "u_a"
    d.mkdir(parents=True)
    (d / "exam_plan.md").write_text("---\nx: 1\n---\n# Plan\n\n## Summary\n_By Claude._\n- do CRC first\n\n"
                                    "## Facts\nnot this\n", "utf-8")
    assert common.unit_plan(a)[1] == "_By Claude._\n- do CRC first"
    assert common.unit_plan(b)[1] == ""
    text = "\n".join(plan_study.unit_plans([a, b, c], NOW))
    assert "do CRC first" in text and "[[units/u_a/exam_plan|AAAA1000 exam plan]]" in text
    assert "BBBB2000" in text and "No plan yet" in text
    assert "SATD3000" not in text


def test_plan_starter_never_overwrites_a_plan(sandbox):
    b = mk("BBBB2000", NOW + timedelta(days=5), "u_b")
    starter = scaffold_vault.plan_starter(b)
    assert "## Summary" in starter and "## Change log" in starter and "scaffold_vault.py" in starter
    assert not common.EMOJI.search(starter)
    p = sandbox["vault"] / "exam_plan.md"
    p.write_text("mine", "utf-8")
    assert common.write_if_absent(p, starter) is False and p.read_text("utf-8") == "mine"


# --- worked examples ---------------------------------------------------------------------------------------------

def test_worked_example_headings_and_maths_checks():
    assert w.headings("## WE1. a\nx\n## WE12. b\n") == [1, 12]
    assert w.math_problems("fine $a_{b}$ and $$c$$\n") == []
    assert "unmatched" in w.math_problems("Since $L in practice\n")[0]
    assert "unbalanced" in w.math_problems(r'x $\mathbf{\text{"P"}}}$' + "\n")[0]
    assert w.math_problems("```\n$ not maths\n```\n") == []


def test_worked_examples_obey_the_freeze_and_need_a_unit():
    src = (PKG / "worked_examples.py").read_text("utf-8")
    assert "work_units(a.unit, a.allow_sat)" in src and "required=True" in src


def test_worked_example_types_are_read_from_the_vault_table(unit_cfg):
    p = common.unit_path(unit_cfg, "worked_examples_types")
    p.parent.mkdir(parents=True)
    p.write_text("| # | Type | Lectures | Why |\n|---|---|---|---|\n| 1 | Root locus sketch | L3 | every year |\n"
                 "| 2 | PID tuning | L5, L6 | |\n| 15 | Bode margins | L12 | scope |\n", "utf-8")
    rows = w.types(unit_cfg)
    assert rows == [(1, "Root locus sketch", "L3"), (2, "PID tuning", "L5, L6"), (15, "Bode margins", "L12")]


# --- unit config validation (R1) ---------------------------------------------------------------------------------

def test_a_broken_config_is_left_out_with_a_warning(unit_cfg, sandbox, capsys):
    import pytest as _pytest
    (sandbox["config"] / "units" / "2099_sc2_abcd1009.yaml").write_text(
        "code: ABCD1009\nname: Broken\nonedrive_folder: x\nexam:\n  start: next tuesday\n  reading_min: ten\n", "utf-8")
    codes = [u["code"] for u in common.load_units()]
    err = capsys.readouterr().err
    assert codes == ["ABCD1003"]
    assert "2099_sc2_abcd1009.yaml" in err and "exam.reading_min: expected integer" in err
    assert "exam: missing 'writing_min'" in err and "'next tuesday' is not a date" in err
    with _pytest.raises(SystemExit, match="ABCD1009|abcd1009"):
        common.load_units(["ABCD1009"])                  # asked for by name: stop and say why


def test_the_example_config_is_valid():
    import yaml

    from pipeline_academic import unit_config
    for p in (Path(__file__).parents[1] / "config.example" / "units").glob("*.yaml"):
        assert unit_config.problems(yaml.safe_load(p.read_text("utf-8"))) == []


def test_the_powershell_runners_call_scripts_that_exist():
    """Since R1 the modules live in src/: a runner must call scripts/<command>.py (a shim), never import from it."""
    import re
    for ps1 in SCRIPTS.glob("*.ps1"):
        text = ps1.read_text("utf-8")
        assert "sys.path.insert(0, 'scripts')" not in text, ps1.name
        for name in set(re.findall(r"scripts\\(\w+)\.py", text)):
            assert (SCRIPTS / f"{name}.py").exists(), f"{ps1.name} calls scripts/{name}.py, which doesn't exist"


def test_no_control_characters_in_the_source():
    r"""A shell heredoc twice turned a regex's \b into a backspace character (book_index 2026-11-27, pipeline
    2026-12-03): a silent bug, since the pattern still compiles. Tabs are the only control character allowed."""
    root = Path(__file__).parents[1]
    files = [*root.glob("src/**/*.py"), *root.glob("scripts/*.py"), *root.glob("tests/*.py"),
             *root.glob("obsidian-plugin/src/*.ts"), *root.glob("obsidian-plugin/test/*.mjs")]
    bad = [f"{f.relative_to(root)}:{i}" for f in files for i, line in enumerate(f.read_text("utf-8").splitlines(), 1)
           if any(ord(c) < 32 and c != "\t" for c in line)]
    assert not bad, bad
