"""Golden test of reconstruct_exam.main with a fake model (REFACTOR_PLAN R4: pinned before main is split): a reply
without the solutions separator is asked for again, the solutions are checked, and both files are written."""
from __future__ import annotations

import os
import sys

import world
from pipeline_academic import common, gemini, reconstruct_exam

UPDATE = os.environ.get("UPDATE_GOLDEN") == "1"
PAPER = ("# Section B: Extended answer (40 marks)\n## Question 21 (10 marks)\nA plant $1/(s+2)$ [inferred: unity "
         "feedback].\n(a) DC gain [4 marks]\n(b) Settling time [6 marks]\n=====SOLUTIONS=====\n## Question 21\n"
         "(a) 0.5 [4]\n(b) 2 s [6]\n*Source: L3 p4*\n")


def test_reconstruction_matches_golden(unit_cfg, sandbox, monkeypatch, capsys):
    rec = common.vault_unit_dir(unit_cfg) / "EXAM_2099" / "exam recall.md"
    rec.parent.mkdir(parents=True)
    rec.write_text("Q21: plant 1/(s+2), DC gain and settling time, 10 marks.\n", "utf-8")
    calls = []

    def fake(pdfs, prompt, texts=None, **kw):
        calls.append(prompt)
        if texts and any(t.startswith("SOLUTIONS TO CHECK") for t in texts):
            return texts[1].split("SOLUTIONS TO CHECK:\n\n", 1)[1]
        return PAPER if len(calls) > 1 else "I could not find a separator in my notes."

    monkeypatch.setattr(gemini, "generate", fake)
    monkeypatch.setattr(gemini, "used_model", lambda: "fake-model")
    world.freeze(monkeypatch, common, reconstruct_exam)
    monkeypatch.setattr(sys, "argv", ["reconstruct_exam.py", "--unit", "ABCD1003"])
    reconstruct_exam.main()
    printed = world.normalise(capsys.readouterr().out)
    snap = dict(world.snapshot(rec.parent), **{"stdout.txt": printed})
    diffs = world.compare_golden("reconstruct", snap, UPDATE)
    assert not diffs, "\n".join(diffs[:30])
    assert len(calls) == 3                                   # an unusable reply, the paper, the solution check
