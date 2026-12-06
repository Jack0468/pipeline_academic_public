"""Any discipline (learning-science review, 2026-12-02): the prompts said 'a third-year electrical engineering student
at the University of Sydney', 'Be strict about physics' and 'quantitative problems' to every student."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from pipeline_academic import common

PROMPTS = Path(__file__).parents[1] / "prompts"


def unit(**extra):
    return {"code": "NURS2001", "name": "Clinical Practice", "exam": {"writing_min": 120, "conditions": "Closed book"},
            **extra}


def test_who_the_prompts_write_for(monkeypatch):
    monkeypatch.delenv("PIPELINE_STUDENT", raising=False)
    assert common.student(unit()) == "a university student"
    monkeypatch.setenv("PIPELINE_STUDENT", "a second-year nursing student at Monash University")
    assert common.student(unit()) == "a second-year nursing student at Monash University"
    assert common.student(unit(student="a first-year medicine student")) == "a first-year medicine student"


@pytest.mark.parametrize("minutes, want", [(120, "a 2 h exam"), (90, "a 1 h 30 min exam"), (45, "a 45 min exam")])
def test_the_exam_length_reads_naturally(minutes, want):
    assert common.exam_length({"exam": {"writing_min": minutes}}) == want


def test_the_recall_prompt_fills_every_placeholder():
    t = (PROMPTS / "recall_questions.md").read_text("utf-8")
    u = unit(student="a second-year nursing student")
    filled = common.fill(t, unit_code=u["code"], unit_name=u["name"], label="L3", student=common.student(u),
                         exam_length=common.exam_length(u), conditions=u["exam"]["conditions"])
    assert "a second-year nursing student" in filled and "a 2 h exam (Closed book)" in filled
    assert not re.findall(r"\{(?:student|exam_length|unit_code|unit_name|label|conditions)\}", filled)


def test_no_prompt_assumes_one_university_or_degree():
    for p in PROMPTS.glob("*.md"):
        text = p.read_text("utf-8")
        for phrase in ("University of Sydney", "third-year electrical", "strict about physics"):
            assert phrase not in text, f"{p.name}: {phrase!r}"
