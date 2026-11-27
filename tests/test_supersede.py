"""adopt_sources.supersede moves old copies aside once the Canvas mirror is the source: only identical files and
same-number files with the same text; everything else stays (REFACTOR_PLAN R4: pinned before the split)."""
from __future__ import annotations

import pymupdf
import pytest

import world
from pipeline_academic import adopt_sources, common

LECTURE = ("Lecture 3: the root locus. Poles move from the open-loop poles to the zeros as the gain grows; the locus "
           "is symmetric about the real axis and the breakaway points satisfy dK/ds = 0.")
OTHER = ("Lecture 3 notes written for a different course entirely: thermodynamics of ideal gases, enthalpy and entropy "
         "balances for steady flow devices.")


def textpdf(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    doc.new_page().insert_textbox(pymupdf.Rect(50, 50, 550, 800), text)
    doc.save(str(path))


@pytest.fixture
def unit(sandbox, monkeypatch):
    world.freeze(monkeypatch, common, adopt_sources)
    u = {"id": "2099_sc2_abcd1003", "code": "ABCD1003", "onedrive_folder": "2099_sc2_abcd1003",
         "sources": {"lectures": ["canvas/Lectures/*Lecture*.pdf"]}}
    base = sandbox["onedrive"] / u["onedrive_folder"]
    textpdf(base / "canvas" / "Lectures" / "ABCD1003_Lecture_3.pdf", LECTURE)
    (base / "old").mkdir(parents=True)
    (base / "old" / "copy.pdf").write_bytes((base / "canvas" / "Lectures" / "ABCD1003_Lecture_3.pdf").read_bytes())
    textpdf(base / "old" / "Lecture 3 v1.pdf", LECTURE + " Updated.")
    textpdf(base / "old" / "Lecture 3 other.pdf", OTHER)
    (base / "old" / "Lecture 3.txt").write_text("notes", "utf-8")
    return u, base


def test_dry_run_moves_nothing(unit, capsys):
    u, base = unit
    adopt_sources.supersede(u, ["old/*"], False, [])
    out = world.normalise(capsys.readouterr().out)
    assert "would move old/copy.pdf -> _superseded/ (identical" in out
    assert "would move old/Lecture 3 v1.pdf -> _superseded/ (same lecture" in out
    assert "keep old/Lecture 3 other.pdf: no" in out and "keep old/Lecture 3.txt: nothing in the sources" in out
    assert not (base / "_superseded").exists()


def test_moves_copies_and_records_them(unit, capsys):
    u, base = unit
    log: list[str] = []
    adopt_sources.supersede(u, ["old/*"], True, log)
    assert sorted(p.name for p in (base / "_superseded" / "old").iterdir()) == ["Lecture 3 v1.pdf", "copy.pdf"]
    assert sorted(p.name for p in (base / "old").iterdir()) == ["Lecture 3 other.pdf", "Lecture 3.txt"]
    moved = (base / "_superseded" / "MOVED.md").read_text("utf-8")
    assert "Nothing was deleted." in moved and moved.count("| 2099-11-16 10:17 | old/") == 2
    assert len(log) == 2 and all(line.startswith("- moved old/") for line in log)
    out = world.normalise(capsys.readouterr().out)
    assert out.count("    moved old/") == 2
