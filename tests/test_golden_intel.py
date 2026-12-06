"""Golden test of ingest_intel.main (REFACTOR_PLAN R4: pinned before main is split): the exam-intel note, the hub
link and the printed output, with a first reply that is unusable (asked again) and a good second one."""
from __future__ import annotations

import os
import sys

import world
from pipeline_academic import common, gemini, ingest_intel
from test_intel import REPLY, UID, unit  # noqa: F401  (unit is a fixture)

UPDATE = os.environ.get("UPDATE_GOLDEN") == "1"


def test_ingest_matches_golden(unit, sandbox, monkeypatch, capsys):  # noqa: F811
    calls = []

    def fake(pdfs, prompt, texts=None, **kw):
        calls.append(prompt)
        return REPLY if len(calls) > 1 else "no sections here"

    monkeypatch.setattr(gemini, "generate", fake)
    monkeypatch.setattr(gemini, "used_model", lambda: "fake-model")
    monkeypatch.setattr(ingest_intel, "work_units", lambda only=None, allow_sat=False: [unit])
    world.freeze(monkeypatch, common, ingest_intel)
    monkeypatch.setattr(sys, "argv", ["ingest_intel.py"])
    ingest_intel.main()
    printed = world.normalise(capsys.readouterr().out)
    hub = sandbox["vault"] / "units" / UID
    snap = {f"vault/units/{UID}/{p.name}": world.normalise(p.read_text("utf-8"))
            for p in (hub / "exam_intel.md", hub / "_unit.md")}
    snap["stdout.txt"] = printed
    diffs = world.compare_golden("intel", snap, UPDATE)
    assert not diffs, "\n".join(diffs[:30])
    assert len(calls) == 2
