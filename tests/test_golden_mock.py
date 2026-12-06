"""Golden test of gen_practice_exam.main end to end with a fake model: inputs, both sections, the rewrite rounds, the
solution check, the key and leak checks, the two files it writes and what it prints (REFACTOR_PLAN R4: pinned before
main is split). Regenerate after an intended change with UPDATE_GOLDEN=1 and review the diff.
"""
from __future__ import annotations

import os
import sys

import pymupdf
import pytest

import world
from pipeline_academic import common, gemini, gen_practice_exam, mock_log
from test_mock_writer import FakeModel

UPDATE = os.environ.get("UPDATE_GOLDEN") == "1"


class FixedSeed:
    def randrange(self, a, b):
        return 12345


@pytest.fixture
def generated(unit_cfg, sandbox, monkeypatch, capsys):
    lec = sandbox["onedrive"] / unit_cfg["onedrive_folder"] / "canvas" / "Lectures"
    lec.mkdir(parents=True)
    for n in (1, 2):
        doc = pymupdf.open()
        doc.new_page().insert_text((72, 72), f"Lecture {n}: root locus and Bode plots")
        doc.save(str(lec / f"ABCD1003_Lecture_{n}.pdf"))
    model = FakeModel(bad=5)

    def fake(pdfs, prompt, texts=None, **kw):
        if prompt.startswith(gen_practice_exam.fill((common.PROMPTS / "practice_exam_verify.md").read_text("utf-8"),
                                                    unit_code="ABCD1003", unit_name="Example Control")[:60]):
            return texts[1].split("SOLUTIONS TO CHECK:\n\n", 1)[1]           # the check changes nothing
        return model(pdfs, prompt, texts)

    monkeypatch.setattr(gemini, "generate", fake)
    monkeypatch.setattr(gemini, "used_model", lambda: "fake-model")
    monkeypatch.setattr(gen_practice_exam.random, "SystemRandom", FixedSeed)
    monkeypatch.setattr(mock_log, "LOGS", sandbox["state"] / "mock_logs")
    world.freeze(monkeypatch, common, gen_practice_exam, mock_log)
    monkeypatch.setattr(sys, "argv", ["gen_practice_exam.py", "--unit", "ABCD1003"])
    model.code = gen_practice_exam.main()
    return model, world.normalise(capsys.readouterr().out)


def test_mock_generation_matches_golden(generated, unit_cfg, sandbox):
    _, printed = generated
    snap = dict(world.snapshot(common.unit_path(unit_cfg, "practice")), **{"stdout.txt": printed})
    diffs = world.compare_golden("mock", snap, UPDATE)
    assert not diffs, "\n".join(diffs[:30])


def test_a_finished_mock_exits_done(generated):
    from pipeline_academic import outcome
    assert generated[0].code == outcome.DONE


def test_the_paper_holds_no_key_and_the_solutions_do(generated, unit_cfg):
    practice = common.unit_path(unit_cfg, "practice")
    q = (practice / "mock_exam_1.md").read_text("utf-8")
    s = (practice / "mock_exam_1_solutions.md").read_text("utf-8")
    assert "seed:" not in q and "mc_key:" not in q and "mock_uid:" in q
    assert "seed: 12345" in s and "mc_key:" in s
    assert q.count("## Question") == 26 and s.count("## Question") == 26
