"""Mock papers and their solutions: the one home of the format (docs/REFACTOR_PLAN.md, R2). Standard library only,
Python 3.10+: share_vault.py copies it next to peer.py for classmates.

A paper looks like this; its solutions file uses the same `## Question k` headings without the sections:

    # Section A: Multiple choice (20 marks)
    ## Question 1 (1 mark, 2 min)
    ...
    A. ...
    # Section B: Extended answer (40 marks)
    ## Question 21 (8 marks, 16 min)
    (a) ... [3 marks]

A model writes a paper and its solutions in one reply, split by SPLIT (split_reply accepts the near-misses).

Two ways to cut a paper into questions, both kept because their callers depend on them:
    question_blocks   a question runs to the next question OR the next `# ` heading (a section heading ends it)
    question_runs     a question runs to the next question only (a following section heading stays inside it)

Question IDs (mock_uid, text_version) are pinned by tests/test_peer.py: classmates' submissions refer to them.
"""
from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Callable
from dataclasses import dataclass

from .markdown import front_matter

SPLIT = "=====SOLUTIONS====="
# The separator the prompts ask for, plus the near-misses models write instead ("===== SOLUTIONS =====",
# "**=====SOLUTIONS=====**", a "# Solutions" heading).
SPLIT_RE = re.compile(
    r"(?im)^[ \t*_>]*=+[ \t]*SOLUTIONS?[ \t]*=+[ \t*_]*$|^#{1,2}[ \t]+(?:worked[ \t]+)?solutions?\b[^\n]*$"
)
# A separator line anywhere in a text, with its newline (used to clean a separator out of a paper).
SPLIT_LINE = r"^[^\n]*=====SOLUTIONS=====[^\n]*(?:\n|\Z)"

QUESTION = re.compile(r"^## Question (\d+)[^\n]*\n?.*?(?=^## Question |^# |\Z)", re.S | re.M)
QUESTION_RUN = re.compile(r"^## Question (\d+)[^\n]*\n(.*?)(?=^## Question |\Z)", re.S | re.M)
SECTION_START = re.compile(r"^# Section[^\n]*\n(?:(?!^## ).*\n)*", re.M)
HEAD_MARKS = re.compile(r"\(([\d.]+)\s*marks?(?:,\s*([\d.]+)\s*min)?", re.I)
PART_START = re.compile(r"^\s*(?:#{2,4}\s*)?\**\(([a-z]|i{1,3}|iv|vi{0,3}|ix|x)\)\**\s")   # (a) or ### (a) Title
PART_MARKS = re.compile(r"\[([\d.]+)\s*marks?\b[^\]\n]*\]", re.I)                         # [4 marks], [2 marks, 8 min]
GROUP_HEADING = re.compile(r"^\s*(#|\*\*)")
OPTION = re.compile(r"^\s*\**\(?([A-H])[.)]\**\s")
ROMAN = ("i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x")

SW = chr(0x23F1)                    # the stopwatch an earlier format used (built at runtime: no emoji in source)
OLD_TIME = r"(?:\s*(?:·\s*" + SW + r"|,)\s*[\d.]+\s*min)?"                    # earlier time formats, so re-runs convert
HEAD_TIME = re.compile(r"^(## Question \d+\s*)\((\d+(?:\.\d+)?)\s*marks?" + OLD_TIME + r"\)", re.I | re.M)


# --- cutting a paper up ------------------------------------------------------------------------------------------

def question_blocks(md: str) -> dict[int, str]:
    """'## Question k' blocks (heading included) by number; a `# ` heading ends a block."""
    return {int(m.group(1)): m.group(0) for m in QUESTION.finditer(md)}


def question_runs(md: str) -> dict[str, str]:
    """Question bodies (heading line excluded) by number as text; each runs to the next question heading."""
    return dict(QUESTION_RUN.findall(md))


def question_runs_with_heading(md: str) -> dict[int, str]:
    """Question blocks (heading included) by number; each runs to the next question heading."""
    parts = re.split(r"(?=^## Question \d+)", md, flags=re.M)
    return {int(re.match(r"## Question (\d+)", p).group(1)): p for p in parts if re.match(r"## Question \d+", p)}


def without_heading(block: str) -> str:
    """A question block without its '## Question k' line."""
    return re.sub(r"^## Question[^\n]*\n", "", block)


def without_question_headings(text: str) -> str:
    """The text with every '## Question k ...' heading removed (wherever it sits in a line)."""
    return re.sub(r"## Question \d+[^\n]*", "", text)


def section_heading(md: str) -> str:
    """The first '# Section ...' heading with any lines before the first question."""
    m = SECTION_START.search(md)
    return m.group(0).rstrip() if m else ""


def section_text(md: str, letter: str) -> str | None:
    """The text of '# Section <letter>' up to the next section, or None if the paper has no such section."""
    m = re.search(rf"^# Section {letter}\b.*?(?=^# Section |\Z)", md, re.S | re.M)
    return m.group(0) if m else None


def split_reply(text: str) -> tuple[str, str]:
    """(questions, solutions) of one model reply. Raises ValueError when there is no separator."""
    m = SPLIT_RE.search(text)                  # whole separator line, including any bold or spacing around it
    if m:
        return text[:m.start()].strip(), text[m.end():].strip()
    if SPLIT in text:                          # the exact separator inside a longer line
        q, s = text.split(SPLIT, 1)
        return q.strip(), s.strip()
    raise ValueError("no solutions separator in the reply")


def set_heading_times(md: str, minutes: Callable[[float], str]) -> str:
    """Every '## Question k (N marks)' heading as '(N marks, M min)', M = minutes(N); earlier formats converted."""
    return HEAD_TIME.sub(lambda mm: f"{mm.group(1)}({mm.group(2)} marks, {minutes(float(mm.group(2)))} min)", md)


# --- parts and marks (peer.py's results templates) ---------------------------------------------------------------

@dataclass(frozen=True)
class Part:
    question: int
    part: str                      # "" for a question without parts, else "a", "c.ii"
    marks: float
    minutes: float | None
    multiple_choice: bool = False


def _next_label(tok: str, letter: str) -> tuple[str, str] | None:
    """(letter, roman) after a part marker; (i) is a letter only straight after (h), likewise (v) and (x)."""
    if tok in ROMAN and not (letter and len(tok) == 1 and ord(tok) == ord(letter) + 1):
        return (letter, tok)
    return (tok, "") if len(tok) == 1 else None


def _part_marks(block: str) -> dict[str, float]:
    """Marks per part label from '[n marks]' tags, in paper order. Several tags inside one part (marks per bullet)
    add up."""
    marks: dict[str, float] = {}
    letter = roman = ""
    for line in block.splitlines()[1:]:
        start = PART_START.match(line)
        if start:
            nxt = _next_label(start.group(1), letter)
            if nxt:
                letter, roman = nxt
        elif GROUP_HEADING.match(line):           # '**Part 2: Reflector [3 marks]**' is a total, not a part's marks
            continue
        label = f"{letter}.{roman}" if letter and roman else letter or roman
        for m in PART_MARKS.finditer(line):
            if label:
                marks[label] = marks.get(label, 0.0) + float(m.group(1))
    for parent in [lab for lab in marks if "." not in lab]:       # (c) [8 marks] and also (c)(i), (c)(ii)
        kids = [lab for lab in marks if lab.startswith(parent + ".")]
        if kids and math.isclose(sum(marks[k] for k in kids), marks[parent]):
            del marks[parent]
        else:
            for k in kids:
                del marks[k]
    return marks


def parse_question(k: int, block: str) -> tuple[list[Part], str]:
    """The parts of one question and a warning ('' if none). Falls back to the whole question when the part marks
    are missing or don't add up to the heading's marks."""
    head = HEAD_MARKS.search(block.splitlines()[0] if block else "")
    if not head:
        return [], f"Q{k}: no marks in the heading, left out of the results template"
    total = float(head.group(1))
    minutes = float(head.group(2)) if head.group(2) else None
    mc = sum(1 for ln in block.splitlines() if OPTION.match(ln)) >= 2
    marks = _part_marks(block)
    if mc or not marks:
        return [Part(k, "", total, minutes, mc)], ""
    if not math.isclose(sum(marks.values()), total):
        return [Part(k, "", total, minutes)], (f"Q{k}: part marks add up to {sum(marks.values()):g}, not {total:g}; "
                                               "recorded as one question")
    return [Part(k, lab, mk, minutes * mk / total if minutes else None) for lab, mk in marks.items()], ""


def parse_paper(md: str) -> tuple[list[Part], list[str]]:
    parts, warnings = [], []
    for k, block in sorted(question_blocks(md).items()):
        ps, warn = parse_question(k, block)
        parts += ps
        if warn:
            warnings.append(warn)
    return parts, warnings


# --- stable IDs ----------------------------------------------------------------------------------------------------

def short_hash(*items: str) -> str:
    return hashlib.sha256("|".join(items).encode("utf-8")).hexdigest()[:6]


def session_label(session: str | None) -> str:
    """A unit config's session ('2026_sc2') as the share and the IDs write it ('2026-S2')."""
    m = re.match(r"(\d{4})_s[c]?(\d)", str(session or "").lower())
    return f"{m.group(1)}-S{m.group(2)}" if m else str(session if session is not None else "session")


def mock_uid(code: str, session: str, number: int, seed: str) -> str:
    """A mock's stable ID: unit, session (2026-S2), mock number and generation seed. Never change this function:
    classmates' submissions refer to its output (pinned in tests/test_peer.py)."""
    return short_hash(code.upper(), session, str(number), str(seed))


def text_version(block: str) -> str:
    """Short hash of a question's text, ignoring blank lines, separators and spacing: a new version on any edit."""
    lines = [" ".join(ln.split()) for ln in block.replace("\r\n", "\n").splitlines()]
    return short_hash("\n".join(ln for ln in lines if ln and ln != "---"))


def seed_of(solutions_md: str, paper_md: str) -> str:
    """The mock's generation seed (solutions front matter), else its generation date, else ''."""
    fs, fp = front_matter(solutions_md.replace("\r\n", "\n")), front_matter(paper_md.replace("\r\n", "\n"))
    return fs.get("seed") or fp.get("seed") or fp.get("generated") or fs.get("generated") or ""


def label(p: dict | Part) -> str:
    """'Q1(c)(ii)' for display."""
    q, part = (p.question, p.part) if isinstance(p, Part) else (p["question"], p["part"])
    return f"Q{q}" + "".join(f"({x})" for x in part.split(".") if x)
