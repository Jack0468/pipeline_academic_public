"""Golden test of extract_handwriting.main with a fake transcriber (REFACTOR_PLAN R4: pinned before main is split):
the transcription note with your open questions, the chunk parts, and a second run that keeps your hand edits."""
from __future__ import annotations

import os
import sys

import pytest

import world
from conftest import UNIT_YAML
from pipeline_academic import common, extract_handwriting, gemini
from test_golden_grade_recall import pdf

UPDATE = os.environ.get("UPDATE_GOLDEN") == "1"


def fake_transcribe(chunk_pdf, prompt, temperature=0.1, retries=5):
    first = int(prompt.split("pages ", 1)[1].split("-", 1)[0])
    return (f"### p. {first} · Root locus\n> [!mine]\n> poles move as k grows\n\n> [!confused]\n> why does it "
            f"start at the poles? (p. {first})")


@pytest.fixture
def run(sandbox, monkeypatch, capsys):
    (sandbox["config"] / "units" / "2099_sc2_abcd1003.yaml").write_text(
        UNIT_YAML.replace('  lectures: ["canvas/*/*Lecture*.pdf"]\n',
                          '  lectures: ["canvas/*/*Lecture*.pdf"]\n  handwritten: ["notes/*.pdf"]\n'), "utf-8")
    pdf(sandbox["onedrive"] / "2099_sc2_abcd1003" / "notes" / "Lecture 3 notes.pdf", 3)
    monkeypatch.setattr(gemini, "pdf_to_markdown", fake_transcribe)
    monkeypatch.setattr(gemini, "model_name", lambda: "fake-model")
    world.freeze(monkeypatch, common, extract_handwriting)

    def go():
        monkeypatch.setattr(sys, "argv", ["extract_handwriting.py", "--chunk", "2", "--workers", "1"])
        extract_handwriting.main()
        return world.normalise(capsys.readouterr().out)
    return go


def test_transcription_matches_golden(run, sandbox):
    printed = run()
    u = common.load_units()[0]
    snap = dict(world.snapshot(common.unit_path(u, "sources")), **{"stdout.txt": printed})
    diffs = world.compare_golden("handwriting", snap, UPDATE)
    assert not diffs, "\n".join(diffs[:30])


def test_your_edits_are_kept_when_the_scan_is_unchanged(run):
    run()
    u = common.load_units()[0]
    note = next(common.unit_path(u, "sources").glob("handwritten_*.md"))
    note.write_text(note.read_text("utf-8").replace("poles move as k grows", "poles move as k grows (checked)"),
                    "utf-8")
    printed = run()
    assert "[kept]" in printed and "(checked)" in note.read_text("utf-8")
