"""00_dashboard/progress.md, the page you tick. One section per unit:

    ## ABCD1001 · exam Tue 17 Nov 09:00
    practice_blocks_done:: 0
    mocks_done:: 0
    - [x] L1 · [[ABCD1001_L1|recall]]
    - [ ] L2 · [[ABCD1001_L2|recall]]

Pure text functions; scripts/progress.py owns the page's location and the lecture list.
"""
from __future__ import annotations

import re

COUNTERS = {"practice": "practice_blocks_done", "mocks": "mocks_done"}


def unit_span(text: str, code: str) -> tuple[int, int] | None:
    """(end of the unit's heading line, end of its section). None if the page has no section for the unit."""
    m = re.search(rf"^## {code}\b.*$", text, re.M)
    if not m:
        return None
    nxt = re.search(r"^## ", text[m.end():], re.M)
    return m.end(), m.end() + (nxt.start() if nxt else len(text) - m.end())


def lecture_line(code: str, label: str) -> str:
    return f"- [ ] {label} · [[{code}_{label}|recall]]"


def section(code: str, exam_heading: str, labels: list[str]) -> list[str]:
    """A new unit section; `exam_heading` is e.g. 'Tue 17 Nov 09:00'."""
    head = [f"## {code} · exam {exam_heading}", "practice_blocks_done:: 0", "mocks_done:: 0", ""]
    return head + [lecture_line(code, lab) for lab in labels] + [""]


def read(text: str) -> dict:
    """{code: {"covered": set(labels), "listed": set(labels), "practice": int, "mocks": int}}"""
    out, cur = {}, None
    for line in text.splitlines():
        h = re.match(r"^##\s+(\S+)\s+·\s+exam\b", line)              # "## <code> · exam <when>" (section())
        if h:
            cur = out.setdefault(h.group(1), {"covered": set(), "listed": set(), "practice": 0, "mocks": 0})
            continue
        if cur is None:
            continue
        c = re.match(r"^\s*[-*]\s+\[([ xX])\]\s+(.+?)(?:\s+·.*)?$", line)   # label = text before " · "
        if c:
            cur["listed"].add(c.group(2))
            if c.group(1).lower() == "x":
                cur["covered"].add(c.group(2))
        f = re.match(r"^(practice_blocks_done|mocks_done)::\s*(\d+)", line.strip())
        if f:
            cur["practice" if f.group(1).startswith("practice") else "mocks"] = int(f.group(2))
    return out


def tick(text: str, code: str, label: str) -> str | None:
    """The page with the unit's lecture ticked, or None if there is nothing to tick."""
    span = unit_span(text, code)
    if not span:
        return None
    sec = text[span[0]:span[1]]
    new = re.sub(rf"^(\s*[-*]\s+)\[ \](\s+{re.escape(label)}(?:\s+·|\s*$))", r"\1[x]\2", sec, count=1, flags=re.M)
    return None if new == sec else text[:span[0]] + new + text[span[1]:]


def bump(text: str, code: str, counter: str) -> str | None:
    """The page with +1 on the unit's counter ('practice' or 'mocks'), or None if the unit or counter is missing."""
    span = unit_span(text, code)
    if not span:
        return None
    field = COUNTERS["practice" if counter == "practice" else "mocks"]
    sec, n = re.subn(rf"^({field}::\s*)(\d+)", lambda x: f"{x.group(1)}{int(x.group(2)) + 1}", text[span[0]:span[1]],
                     count=1, flags=re.M)
    return text[:span[0]] + sec + text[span[1]:] if n else None


def add_lectures(text: str, code: str, labels: list[str]) -> str:
    """The page with lecture lines added at the end of the unit's section (the section must exist)."""
    _, cut = unit_span(text, code)
    block = "".join(lecture_line(code, lab) + "\n" for lab in labels)
    return text[:cut].rstrip() + "\n" + block + "\n" + text[cut:].lstrip("\n")
