"""Your shorthand legend for handwriting transcription (scripts/notation.py)."""
from __future__ import annotations

from pipeline_academic import common, notation, unit_config


def test_defaults_and_a_unit_symbol():
    u = {"notation": [{"symbol": "a Y with a dot", "write": "ant", "means": "antenna"},
                      {"symbol": "sgl", "write": "sig", "means": "signal (my way)"}]}
    rows = notation.entries(u)
    assert ("a Y with a dot", "ant", "antenna") in rows
    assert [r for r in rows if r[1] == "sig"] == [("sgl", "sig", "signal (my way)")]     # the unit's wins
    text = notation.legend(u)
    assert "| circle with a big cross through it | `⊗` |" in text and "upper [band of our passband]" in text


def test_the_legend_has_no_emojis():
    assert not common.EMOJI.search(notation.legend({})) and common.no_emoji(notation.legend({})) == notation.legend({})


def test_notation_is_checked_in_the_config():
    base = {"code": "ABCD1001", "name": "x", "onedrive_folder": "x",
            "exam": {"start": "2099-01-01T09:00", "reading_min": 10, "writing_min": 120}}
    assert unit_config.problems(dict(base, notation=[{"write": "ant"}])) == []
    assert unit_config.problems(dict(base, notation=[{"means": "no write"}])) == ["notation[0]: missing 'write'"]
