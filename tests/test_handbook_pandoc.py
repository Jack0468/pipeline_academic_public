"""build_handbook.to_pandoc on a sample handbook (REFACTOR_PLAN R4: pinned before the split): untagged, and tagged
with figure pages, worked examples and the index pointers."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from pipeline_academic import build_handbook

HERE = Path(__file__).parent
SAMPLE = (HERE / "fixtures" / "handbook" / "handbook.md").read_text("utf-8")
CASES = {
    "plain": dict(),
    "tagged": dict(tag=True, sec_figs={"1": [3, 4], "3": [7]}, n_figpages=2, sec_we={"2": [(1, 5), (2, 9)]},
                   worked=True),
}


@pytest.mark.parametrize("name", CASES)
def test_to_pandoc_matches_golden(name):
    got = build_handbook.to_pandoc(SAMPLE, **CASES[name])
    golden = HERE / "golden" / "handbook_pandoc" / f"{name}.md"
    if os.environ.get("UPDATE_GOLDEN") == "1":
        golden.parent.mkdir(parents=True, exist_ok=True)
        golden.write_bytes(got.encode("utf-8"))
    assert got == golden.read_bytes().decode("utf-8")
