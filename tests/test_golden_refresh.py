"""Golden-file test of the refresh chain on the synthetic world: marks, plan_study, scaffold_vault, pace_recall,
link_slides, in refresh.ps1's order, with the clock fixed. Every file they write is compared byte for byte with
tests/golden/refresh/ (REFACTOR_PLAN R0: the refactor must not change one output byte).

After an intended output change, regenerate and review the diff in git:
    set UPDATE_GOLDEN=1 && python -m pytest tests/test_golden_refresh.py
"""
from __future__ import annotations

import os
import sys

import pytest
import world

import common
import link_slides
import marks
import pace_recall
import plan_study
import scaffold_vault

UPDATE = os.environ.get("UPDATE_GOLDEN") == "1"


def run(monkeypatch, module, *args):
    monkeypatch.setattr(sys, "argv", [module.__name__ + ".py", *args])
    module.main()


@pytest.fixture
def refreshed(sandbox, monkeypatch, capsys):
    world.freeze(monkeypatch, common, marks, plan_study, scaffold_vault)
    monkeypatch.setattr(marks, "copy_locked", lambda p: p)        # read the workbook in place: no temp copies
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



def test_share_export_matches_golden(refreshed, sandbox, monkeypatch, capsys):
    import peer
    import share_vault
    share = sandbox["out"].parent / "share"
    monkeypatch.setenv("SHARE_PATH", str(share))
    world.freeze(monkeypatch, share_vault, peer)
    run(monkeypatch, share_vault)
    printed = world.normalise(capsys.readouterr().out)
    snap = dict(world.snapshot(share), **{"stdout.txt": printed})
    copied = snap["share/peer.py"].replace("\r\n", "\n")
    assert copied == world.Path(peer.__file__).read_text("utf-8")      # an exact copy of the tool
    snap["share/peer.py"] = "(a copy of scripts/peer.py)"
    diffs = world.compare_golden("share", snap, UPDATE)
    assert not diffs, "\n".join(diffs[:30])
    assert not any("_submissions/" in rel and rel.endswith(".csv") for rel in snap)
