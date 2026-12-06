"""build_handbook.pdf end to end, with the real pandoc and xelatex (REFACTOR_PLAN R4: pinned before the split).

A small handbook citing slides of three generated lecture decks is printed twice: the handbook with its slide
figures and A-Z index, and the combined print with the worked examples as a section. What is pinned is what a reader
sees: the text of every page (headers, edge tabs, index entries and their page numbers) and the build report.

Slow (about a minute, xelatex runs several times), so it runs only with PIPELINE_SLOW_TESTS=1 and when pandoc and
xelatex are on PATH:  PIPELINE_SLOW_TESTS=1 pytest tests/test_handbook_pdf.py
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

import world
from pipeline_academic import build_handbook, common

HERE = Path(__file__).parent
FIX = HERE / "fixtures" / "handbook_pdf"
UPDATE = os.environ.get("UPDATE_GOLDEN") == "1"

pytestmark = pytest.mark.skipif(
    os.environ.get("PIPELINE_SLOW_TESTS") != "1" or not (shutil.which("pandoc") and shutil.which("xelatex")),
    reason="slow print test: set PIPELINE_SLOW_TESTS=1 (needs pandoc and xelatex)")

SLIDES = {3: ["Root locus", "Rules of the locus", "Breakaway points"],
          5: ["Second-order systems", "Damping ratio and natural frequency"],
          8: ["Frequency response", "Bode plots"]}


def deck(path: Path, titles: list[str]) -> None:
    """A lecture deck: one 16:9 slide per title, dark text on white with a few lines of body text."""
    import pymupdf
    doc = pymupdf.open()
    for t in titles:
        page = doc.new_page(width=960, height=540)
        page.insert_text((60, 90), t, fontsize=34)
        for k in range(4):
            page.insert_text((60, 170 + 50 * k), f"{t}: point {k + 1} of the slide body", fontsize=20)
        page.draw_rect(pymupdf.Rect(600, 300, 900, 500), color=(0.1, 0.2, 0.6), width=3)
    doc.save(str(path))
    doc.close()


def page_texts(pdf: Path) -> str:
    import pymupdf
    with pymupdf.open(str(pdf)) as doc:
        return "".join(f"===== page {i + 1} of {doc.page_count}\n{p.get_text('text').rstrip()}\n"
                       for i, p in enumerate(doc))


@pytest.fixture
def unit(unit_cfg, sandbox):
    u = unit_cfg
    for n, titles in SLIDES.items():
        d = common.unit_dir(u) / "canvas" / f"Week {n}"
        d.mkdir(parents=True, exist_ok=True)
        deck(d / f"ABCD1003_Lecture_{n}.pdf", titles)
    for key, name in (("handbook", "handbook.md"), ("worked_examples", "worked_examples.md")):
        p = common.unit_path(u, key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes((FIX / name).read_bytes())
    return u


@pytest.mark.parametrize("worked", [False, True], ids=["handbook", "combined"])
def test_pdf_matches_golden(unit, worked, capsys):
    out = build_handbook.pdf(unit, worked=worked)
    printed = world.normalise(capsys.readouterr().out)
    snap = {"stdout.txt": printed, "pages.txt": page_texts(out)}
    diffs = world.compare_golden(f"handbook_pdf/{'combined' if worked else 'handbook'}", snap, UPDATE)
    assert not diffs, "\n".join(diffs[:30])
