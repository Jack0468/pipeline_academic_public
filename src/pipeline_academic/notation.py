"""Your note-taking shorthand, so transcription reads it and every later step understands it.

A default legend (common engineering shorthand) plus each unit's own symbols from its config:

    notation:
      - {symbol: "a Y with a dot", write: "ant", means: "antenna"}

The legend goes to the handwriting transcription (extract_handwriting.py), which keeps your shorthand as written but
writes each symbol the same way every time, so the recall check, mocks and the handbook can read it. One mark has a
job beyond shorthand: a circle with a cross (written as ⊗) beside an answer means "written with notes open", and the
recall check does not count it as recalled (prompts/grade_recall.md).
"""
from __future__ import annotations

USED_NOTES = "⊗"
# (how it looks on paper, how the transcription writes it, what it means)
DEFAULT = [
    ("down / up arrow", "↓ / ↑", "decreases / increases"),
    ("w/  and  w/o", "w/  w/o", "with / without"),
    ("three dots, point up", "∴", "therefore"),
    ("three dots, point down", "∵", "because"),
    ("triangle", "Δ", "change in"),
    ("s.t.", "s.t.", "such that"),
    ("sig", "sig", "signal"),
    ("-ve / +ve", "-ve / +ve", "negative / positive"),
    ("two short strokes under words of the line above (ditto marks)", '"', "repeat those words of the line above"),
    ("circle with a big cross through it", USED_NOTES, "answered with notes open, not from memory"),
]


def entries(u: dict) -> list[tuple[str, str, str]]:
    """The default legend with the unit's own symbols; a unit entry replaces a default with the same `write`."""
    own = [(str(e.get("symbol", "")), str(e.get("write", "")), str(e.get("means", "")))
           for e in (u.get("notation") or []) if isinstance(e, dict) and e.get("write")]
    taken = {w for _, w, _ in own}
    return [e for e in DEFAULT if e[1] not in taken] + own


def legend(u: dict) -> str:
    """The legend as a block for the transcription prompt."""
    rows = "\n".join(f"| {s} | `{w}` | {m} |" for s, w, m in entries(u))
    return ("THE STUDENT'S SHORTHAND (recognise these; write each one as shown, never expand it, except ditto marks):\n"
            "| On paper | Write it as | Means |\n|---|---|---|\n" + rows + "\n"
            "- Ditto marks: write the repeated words from the line above in square brackets where the marks are, e.g. "
            "`upper [band of our passband]`.\n"
            f"- `{USED_NOTES}` beside an answer: keep it at the start of that item, it matters to the recall check.")
