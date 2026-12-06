"""unit_inputs: one resolver for every input, and the checks that catch moved or duplicated lecture files.

Ported from the scratch suite (test_unit_inputs).
"""
from __future__ import annotations

import builtins

import pytest

from pipeline_academic import gen_practice_exam as g
from pipeline_academic import unit_inputs as ui

UID = "2026_sc2_abcd1002"


@pytest.fixture
def unit(sandbox):
    import pymupdf
    base = sandbox["onedrive"] / UID
    vault = sandbox["vault"] / "units" / UID
    for d in ("canvas/Lectures", "lecture", "xtra_resources", "exam_info_research", "notes"):
        (base / d).mkdir(parents=True)
    (vault / "recall").mkdir(parents=True)
    (vault / "sources").mkdir(parents=True)
    for n in (1, 2, 3):
        (base / "canvas/Lectures" / f"Lecture{n}.pdf").write_bytes(f"canvas L{n}".encode())
        (vault / "recall" / f"ABCD1002_L{n}.md").write_text("x", "utf-8")
    (base / "lecture" / "Lecture2.pdf").write_bytes(b"old L2, different bytes")
    doc = pymupdf.open()
    doc.new_page()
    doc.save(str(base / "xtra_resources" / "condensed.pdf"))           # a real PDF: mocks check readability
    (base / "exam_info_research" / "post.png").write_bytes(b"png")
    (base / "notes" / "scan.pdf").write_bytes(b"scan")
    (base / "stray.pdf").write_bytes(b"stray")
    (base / "canvas/Lectures" / "copy_of_L1.pdf").write_bytes(b"canvas L1")     # identical bytes to Lecture1
    (vault / "exam_intel.md").write_text("intel", "utf-8")
    return {"id": UID, "code": "ABCD1002", "onedrive_folder": UID,
            "sources": {"lectures": ["lecture/Lecture*.pdf"], "handwritten": ["notes/*.pdf"],
                        "practice": ["nothing/*.pdf"], "practice_attempts": ["practice_q/*.pdf"]}}


def test_moved_lectures_and_dead_globs_are_reported(unit):
    inp = ui.resolve(unit)
    crit, warn = ui.problems(unit, inp)
    assert len(inp.lectures) == 1 and any("only 1 lecture PDF" in m for m in crit)
    assert any("'nothing/*.pdf' matches no file" in m for m in warn)
    assert not any("practice_q" in m for m in warn)                      # empty attempt folders are normal
    assert any("scan.pdf has no transcription" in m for m in warn)
    assert [p.name for p in inp.reference] == ["condensed.pdf"]          # xtra_resources/ by default
    assert [p.name for p in inp.intel_items] == ["post.png"]             # exam_info_research/ by default
    assert inp.notes["intel"] and inp.notes["intel"].name == "exam_intel.md"


def test_two_pdfs_for_one_lecture_is_critical(unit):
    unit["sources"]["lectures"] = ["canvas/Lectures/Lecture*.pdf", "lecture/Lecture*.pdf"]
    crit, _ = ui.problems(unit, ui.resolve(unit))
    assert any(m.startswith("L2 is found 2 times") for m in crit)


def test_single_source_of_truth(unit, monkeypatch):
    unit["sources"]["lectures"] = ["canvas/Lectures/Lecture*.pdf"]
    inp = ui.resolve(unit)
    crit, _ = ui.problems(unit, inp)
    assert not crit
    left = {p.name for p in ui.uncovered(unit, inp)}
    assert "stray.pdf" in left and "Lecture2.pdf" in left              # outside every glob
    assert "copy_of_L1.pdf" not in left                                # the Canvas mirror is listed in canvas.md
    rep = ui.report(unit, inp)
    assert "L1 canvas/Lectures/Lecture1.pdf" in rep and "exam intel note: 1" in rep

    real_open = builtins.open

    def locked_open(p, *a, **k):
        if str(p).endswith("stray.pdf"):
            raise PermissionError(13, "locked")
        return real_open(p, *a, **k)

    monkeypatch.setattr(builtins, "open", locked_open)
    assert "stray.pdf" in {p.name for p in ui.uncovered(unit, inp)}    # a locked file is listed, not a crash


def test_mocks_get_the_reference_notes(unit):
    unit["sources"]["lectures"] = ["canvas/Lectures/Lecture*.pdf"]
    _, _, practice, _, _, texts = g.inputs(unit, ui.resolve(unit))
    assert any(t.startswith("REFERENCE NOTES") for t in texts)
    assert any(p.name == "condensed.pdf" for p in practice)
