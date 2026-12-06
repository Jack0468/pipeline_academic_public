"""Saved model replies (good, malformed, cut off) run through today's parsers, without AI calls.

These pin the raw parsers. Since R3 the recall and practice checks and the solution check no longer use them
unvalidated: ai.tasks turns a malformed or cut-off reply into an error and asks again (tests/test_ai.py).
"""
from __future__ import annotations

from pathlib import Path

import pytest

from pipeline_academic import grade_recall
from pipeline_academic import mock_writer as mw

REPLIES = Path(__file__).parent / "fixtures" / "replies"


def reply(name: str) -> str:
    return (REPLIES / name).read_text("utf-8")


def test_grade_recall_good_reply_gives_the_summary():
    md, data = grade_recall.parse_result(reply("grade_recall_good.md"))
    assert md.startswith("# Recall check") and "```json" not in md
    assert data["total"] == 3 and len(data["items"]) == 2
    assert grade_recall.score(data) == pytest.approx((1 + 0.5) / 2)        # the deferred prompt is not a miss


@pytest.mark.parametrize("name", ["grade_recall_malformed.md", "grade_recall_cutoff.md"])
def test_grade_recall_bad_summary_is_silently_empty(name):
    """The raw helper still returns {}; the checks themselves go through ai.tasks.RECALL_CHECK."""
    text = reply(name)
    md, data = grade_recall.parse_result(text)
    assert data == {} and md == text
    assert grade_recall.score(data) is None


def test_cut_off_mock_section_has_no_solutions_separator():
    with pytest.raises(ValueError):
        mw.split_reply(reply("mock_section_cutoff.md"))


def test_cut_off_mock_section_keeps_the_incomplete_question():
    """Open (mock writing keeps its own loop): a question cut off mid-options (Q2 has 2 of 4) is not detected."""
    qs = mw.blocks(reply("mock_section_cutoff.md"))
    assert sorted(qs) == [1, 2] and "C." not in qs[2]
