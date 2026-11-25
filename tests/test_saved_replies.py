"""Saved model replies (good, malformed, cut off) run through today's parsers, without AI calls.

These pin what happens NOW, including the silent failures REFACTOR_PLAN R3 removes: a malformed or cut-off summary
is accepted as "no summary" instead of being an error that is retried. When R3 converts a task, its test here
changes on purpose (a clear error, then a retry).
"""
from __future__ import annotations

from pathlib import Path

import pytest

import grade_recall
import mock_writer as mw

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
    """R3 target: this becomes an error and a retry instead."""
    text = reply(name)
    md, data = grade_recall.parse_result(text)
    assert data == {} and md == text
    assert grade_recall.score(data) is None


def test_cut_off_mock_section_has_no_solutions_separator():
    with pytest.raises(ValueError):
        mw.split_reply(reply("mock_section_cutoff.md"))


def test_cut_off_mock_section_keeps_the_incomplete_question():
    """R3 target: a question cut off mid-options (Q2 has 2 of 4) is not detected by the block parser."""
    qs = mw.blocks(reply("mock_section_cutoff.md"))
    assert sorted(qs) == [1, 2] and "C." not in qs[2]
