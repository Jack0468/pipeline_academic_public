"""book_index.build on the sample handbook (REFACTOR_PLAN R4: pinned before the split): section titles, Use-when
phrases, Lookup phrases, concepts, names and acronyms, see-references and extra terms, rendered as printed."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from pipeline_academic import book_index

HERE = Path(__file__).parent
EXTRA = ["", "## 4. Plots and charts (L9)", "**Use when:** reading a Bode plot or a Smith chart.",
         "Read the gain on the Bode plot, then use the Smith chart for matching (L9 p.4).",
         "A PID controller adds a zero; the PID gains trade speed for overshoot. Tune the PID last.",
         "Nyquist showed the encirclement rule; the Nyquist plot counts encirclements.",
         "Stability matters: check stability first."]
LINES = (HERE / "fixtures" / "handbook" / "handbook.md").read_text("utf-8").splitlines() + EXTRA


@pytest.mark.skipif(shutil.which("pandoc") is None, reason="the index renders its terms with pandoc")
def test_index_matches_golden():
    pages = {i: 1 + i // 12 for i in range(len(LINES))}
    ix = book_index.build(LINES, pages, {("L9", 4): 6}, {"1": [5], "4": [6]},
                          see={"locus": "root locus"}, terms=["overshoot"])
    got = book_index.render(ix)
    golden = HERE / "golden" / "book_index" / "index.tex"
    if os.environ.get("UPDATE_GOLDEN") == "1":
        golden.parent.mkdir(parents=True, exist_ok=True)
        golden.write_bytes(got.encode("utf-8"))
    assert got == golden.read_bytes().decode("utf-8")
    terms = {d["term"] for d in ix.e.values()}
    assert {"PID", "Nyquist plot"} <= terms and "Stability" not in terms   # a word also used in lowercase is no name
    assert {"Smith chart", "Bode plot"} <= terms          # a name is indexed with the word that usually follows it
