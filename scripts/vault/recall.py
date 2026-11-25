"""Recall files (recall/<CODE>_<label>.md): the exam-style problems section and its numbered problems.

    ## Exam-style problems
    1. A plant ... [2 marks]
    2. ... (a) ... [3 marks]
    > [!answer]- Answers
"""
from __future__ import annotations

import re

TITLE = "Exam-style problems"
# The section with its heading; later '## Exam-style ...' headings (a continuation) stay inside it.
EXAM_STYLE = re.compile(r"^## Exam-style problems.*?(?=^## (?!Exam-style)|\Z)", re.S | re.M)
PROBLEM = re.compile(r"^(\d+)\. (.*?)(?=^\d+\. |\Z)", re.S | re.M)


def exam_style(md: str) -> str | None:
    """The exam-style problems section, heading included; None if the file has none."""
    m = EXAM_STYLE.search(md)
    return m.group(0) if m else None


def problems(md: str) -> list[tuple[str, str]]:
    """(number, question text) of each exam-style problem, without its pace total or answers."""
    sec = exam_style(md)
    if not sec:
        return []
    return [(m.group(1), re.split(r"\*\*Problem total|> \[!answer\]", m.group(2))[0]) for m in PROBLEM.finditer(sec)]
