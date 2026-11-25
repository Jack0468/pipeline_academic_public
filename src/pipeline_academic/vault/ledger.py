"""Append-once keyed lines: the lines scripts add to notes that are yours (the error log, the notes-sheet and handbook
to-do lists, Canvas marker feedback).

Each line carries a key in an HTML comment (`<!-- recall:recall_L3:2 -->`). A line is added only if its key is not in
the note yet, under a section heading added the first time. A re-run of the same check can first drop that check's
earlier lines (they may hold superseded verdicts), optionally keeping the ones you ticked. Nothing else in the note
changes.
"""
from __future__ import annotations

from collections.abc import Iterable


def append_once(text: str, entries: Iterable[tuple[str, str]], heading: str, heading_found: str | None = None,
                replace: str | None = None, keep_ticked: bool = False) -> tuple[str | None, int]:
    """(new text, lines added), or (None, 0) when there is nothing to add (then the note must not be written).

    entries        (key, line) pairs in order; a line is added when its key is not already in the note
    heading        the `## ...` heading put above the first added lines
    heading_found  the text that shows the heading is already there (default: the heading itself)
    replace        drop every existing line containing this text first (a re-check replaces its lines)
    keep_ticked    with `replace`: keep lines you ticked (`- [x] ...`)
    """
    if replace is not None:
        kept = [ln for ln in text.splitlines() if replace not in ln or (keep_ticked and ln.startswith("- [x]"))]
        text = "\n".join(kept) + "\n"
    new = [line for key, line in entries if key not in text]
    if not new:
        return None, 0
    head = "" if (heading_found or heading) in text else f"\n\n{heading}\n"
    return text.rstrip() + head + "\n" + "\n".join(new) + "\n", len(new)
