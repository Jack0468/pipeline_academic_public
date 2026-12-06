"""Golden-file test of the refresh chain on the synthetic world: marks, plan_study, scaffold_vault, pace_recall,
link_slides, in refresh.ps1's order, with the clock fixed. Every file they write is compared byte for byte with
tests/golden/refresh/ (REFACTOR_PLAN R0: the refactor must not change one output byte).

After an intended output change, regenerate and review the diff in git:
    set UPDATE_GOLDEN=1 && python -m pytest tests/test_golden_refresh.py
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

import world
from pipeline_academic import common, link_slides, marks, pace_recall, plan_study, scaffold_vault

UPDATE = os.environ.get("UPDATE_GOLDEN") == "1"


def run(monkeypatch, module, *args):
    monkeypatch.setattr(sys, "argv", [module.__name__ + ".py", *args])
    module.main()


@pytest.fixture
def refreshed(sandbox, monkeypatch, capsys):
    world.freeze(monkeypatch, common, marks, plan_study, scaffold_vault)
    monkeypatch.setattr(tempfile, "tempdir", str(sandbox["out"].parent / "tmp"))   # temp copies land here
    (sandbox["out"].parent / "tmp").mkdir(exist_ok=True)
    world.build(sandbox)
    for m in (marks, plan_study, scaffold_vault, pace_recall, link_slides):
        run(monkeypatch, m)
    printed = capsys.readouterr().out
    return world.snapshot(sandbox["vault"], sandbox["out"], sandbox["state"]), world.normalise(printed)


def test_refresh_outputs_match_golden(refreshed):
    snap, printed = refreshed
    snap = dict(snap, **{"stdout.txt": printed})
    diffs = world.compare_golden("refresh", snap, UPDATE)
    assert not diffs, "\n".join(diffs[:30])


def test_the_sat_unit_is_left_alone(refreshed, sandbox):
    snap, printed = refreshed
    assert not any("2099_sc2_abcd1001/" in rel for rel in snap)          # no hub, logs or plan for a sat unit
    assert "ABCD1001: exam sat" in printed                               # and the freeze says so


def test_refresh_is_idempotent(refreshed, sandbox, monkeypatch, capsys):
    """The second refresh differs from the first in one way only (plan_study runs before scaffold_vault, so the
    first study plan has no unit plans yet). From then on a refresh with nothing new changes nothing."""
    first, _ = refreshed
    snaps = []
    for _ in range(2):
        for m in (marks, plan_study, scaffold_vault, pace_recall, link_slides):
            run(monkeypatch, m)
        snaps.append(world.snapshot(sandbox["vault"], sandbox["out"], sandbox["state"]))
    capsys.readouterr()
    assert {k for k in first if first[k] != snaps[0][k]} == {"vault/00_dashboard/study_plan.md"}
    assert snaps[1] == snaps[0]


def test_marks_work_back_from_the_target(refreshed, sandbox):
    m = world.marks_json(sandbox)
    u = m["units"]["ABCD1003"]
    assert u["banked"] == pytest.approx(10 * 0.8 + 10 * 0.75 + 20 * 15.5 / 20)   # quiz 2 assumed at 0.75
    assert u["exam_weight"] == pytest.approx(0.6)
    assert u["exam_needed"]["80"] == pytest.approx((80 - u["banked"]) / 0.6)



SCRIPTS = Path(__file__).parents[1] / "src" / "pipeline_academic"   # the shared tool is copied from here
TOOL = ["peer.py", "vault/__init__.py", "vault/markdown.py", "vault/paper.py"]     # the classmates' tool


@pytest.fixture
def exported(refreshed, sandbox, monkeypatch, capsys):
    from pipeline_academic import peer, share_vault
    share = sandbox["out"].parent / "share"
    monkeypatch.setenv("SHARE_PATH", str(share))
    world.freeze(monkeypatch, share_vault, peer)
    run(monkeypatch, share_vault)
    return share, world.normalise(capsys.readouterr().out)


def test_share_export_matches_golden(exported):
    share, printed = exported
    snap = dict(world.snapshot(share), **{"stdout.txt": printed})
    for rel in TOOL:                    # exact copies of the code; stored as a note so a code edit isn't a diff here
        assert snap[f"share/{rel}"].replace("\r\n", "\n") == (SCRIPTS / rel).read_text("utf-8"), rel
        snap[f"share/{rel}"] = f"(a copy of scripts/{rel})"
    diffs = world.compare_golden("share", snap, UPDATE)
    assert not diffs, "\n".join(diffs[:30])
    assert not any("_submissions/" in rel and rel.endswith(".csv") for rel in snap)


def test_the_shared_tool_runs_on_its_own(exported, tmp_path):
    """A classmate runs the copy in the share, with nothing installed and none of the pipeline beside it."""
    share, _ = exported
    alone = tmp_path / "share"
    shutil.copytree(share, alone)
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "SHARE_PATH")}
    env["PEER_HOME"] = str(tmp_path / "home")
    out = subprocess.run([sys.executable, "-I", str(alone / "peer.py"), "where"], cwd=tmp_path,
                         capture_output=True, text=True, encoding="utf-8", env=env)
    assert out.returncode == 0, out.stderr
    assert str(alone) in out.stdout                                    # found the folder it is in


def test_marks_leaves_no_temporary_copy_of_the_results_sheet(refreshed, sandbox):
    """Queued fix (2026-11-15 audit): the temporary copies of results.xlsx were never deleted."""
    assert list((sandbox["out"].parent / "tmp").iterdir()) == []


def test_a_sat_unit_gets_no_share_of_the_plan(refreshed, sandbox):
    """Queued fix (found by the R0 golden test): the sat unit kept a weight, so the others' shares read low."""
    plan = (sandbox["vault"] / "00_dashboard" / "study_plan.md").read_text("utf-8")
    rows = {ln.split("|")[1].strip(): ln for ln in plan.splitlines() if ln.startswith("| ABCD")}
    assert rows["ABCD1001"].rstrip().endswith("| 0 | 0% |")
    shares = [int(rows[c].rstrip(" |").rsplit("|", 1)[1].strip().rstrip("%")) for c in ("ABCD1003", "ABCD1004")]
    assert sum(shares) in (99, 100, 101)                     # the open units share the whole plan
