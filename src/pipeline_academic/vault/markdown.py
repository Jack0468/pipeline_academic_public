"""Front matter and `## section` handling for any vault note. Standard library only, Python 3.10+ (it is copied into
the share with peer.py).

Text read with read_text() always has "\\n" newlines; the patterns also accept "\\r\\n" for text read as bytes
(migrate_vault.py and check_vault.py keep each file's own newlines).
"""
from __future__ import annotations

import re

# The front-matter block at the very top of a note, with the newline after the closing ---.
FRONT = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.S)
# The same with its newlines captured, for edits that must keep a file's newline style byte for byte.
FRONT_RAW = re.compile(r"\A---(\r?\n)(.*?)(\r?\n)---(\r?\n)", re.S)


def front_matter(md: str) -> dict[str, str]:
    """The note's `key: value` properties as strings. Lines without a value (list headers such as `authors:`) and
    list items are left out; values keep their quotes."""
    m = FRONT.match(md)
    if not m:
        return {}
    return {k.strip(): v.strip() for k, _, v in (ln.partition(":") for ln in m.group(1).splitlines()) if v.strip()}


def strip_front(md: str) -> str:
    """The note without its front matter."""
    return FRONT.sub("", md, count=1)


def split_front(md: str) -> tuple[str, str]:
    """(front-matter block including both --- lines and the newline after them, body). ('', md) without one."""
    m = FRONT.match(md)
    return (m.group(0), md[m.end():]) if m else ("", md)


def section_span(md: str, title: str) -> tuple[int, int] | None:
    """(start, end) of the body of the first `## <title>...` section: from after its heading line to the next
    `## ` heading or the end. None if there is no such heading."""
    m = re.search(rf"^## {re.escape(title)}[^\n]*\n", md, re.M)
    if not m:
        return None
    nxt = re.search(r"^## ", md[m.end():], re.M)
    return m.end(), (m.end() + nxt.start() if nxt else len(md))


def section(md: str, title: str) -> str:
    """Body of the `## <title>` section, stripped ('' if there is none)."""
    span = section_span(md, title)
    return md[span[0]:span[1]].strip() if span else ""


def drop_sections(md: str, pattern: str) -> str:
    """md without every `## ` section whose title matches the regex `pattern` (heading and body)."""
    return re.sub(rf"(?ms)^## (?:{pattern})\b.*?(?=^## |\Z)", "", md)


# --- editing properties ------------------------------------------------------------------------------------------

def add_property(md: str, key: str, value: str) -> str:
    """md with `key: value` added at the top of its front matter (or in a new one)."""
    if re.match(r"---\r?\n", md):
        return re.sub(r"\A---\r?\n", f"---\n{key}: {value}\n", md, count=1)
    return f"---\n{key}: {value}\n---\n" + md


def set_property(md: str, key: str, value: str) -> str:
    """md with front-matter `key` set to value, replacing an existing one."""
    m = re.match(r"---\r?\n(.*?)\r?\n---\r?\n", md, re.S)
    if m and re.search(rf"(?m)^{re.escape(key)}:", m.group(1)):
        body = re.sub(rf"(?m)^{re.escape(key)}:.*$", f"{key}: {value}", m.group(1), count=1)
        return md[:m.start(1)] + body + md[m.end(1):]
    return add_property(md, key, value)


def keep_properties(md: str, keys: set[str]) -> str:
    """md with only the listed properties left in its front matter (unchanged without one)."""
    if not md.startswith("---"):
        return md
    _, fm, body = md.split("---", 2)
    keep = [ln for ln in fm.strip().splitlines() if ln.split(":", 1)[0].strip() in keys]
    return "---\n" + "\n".join(keep) + "\n---" + body
