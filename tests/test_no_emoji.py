"""common.no_emoji: words for known emojis, other pictographs dropped, nothing else in the text changed."""
from __future__ import annotations

from pipeline_academic import common


def test_known_emojis_become_words():
    assert common.no_emoji("\u2705 done, \u274c not") == "correct done, wrong not"


def test_a_bracket_left_by_a_dropped_emoji_is_tidied():
    assert common.no_emoji("(\U0001F4A1 idea)") == "(idea)"


def test_other_brackets_are_left_alone():
    """Queued fix (2026-11-15 audit): '( ' was changed to '(' across whole files."""
    text = r"f( x) and $\left( a \right)$ and ( spaced )"
    assert common.no_emoji(text) == text
