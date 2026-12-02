"""The unit config schema (config/units/<year>_<session>_<code>.yaml; config.example/ shows every field), checked when
the units load, so a missing or mistyped field is one clear message, not a KeyError in the middle of a run
(docs/REFACTOR_PLAN.md, R1).

Only what the scripts rely on is required. Every other field is optional, but a field that is present must have the
right type.
"""
from __future__ import annotations

import os
import re
from datetime import datetime

from pipeline_academic.ai.schema import errors

STR, INT, NUM = {"type": "string"}, {"type": "integer"}, {"type": "number"}
STRINGS = {"type": "array", "items": STR}
UNIT = {
    "type": "object",
    "required": ["code", "name", "onedrive_folder", "exam"],
    "properties": {
        "code": STR, "name": STR, "session": STR, "results_sheet": STR, "onedrive_folder": STR,
        "student": STR,      # who the AI writes for, e.g. "a second-year nursing student" (common.student)
        "cp": INT, "eihwam_weight": INT, "confidence": {"type": "integer", "minimum": 1},
        "vault_layout": {"enum": [1, 2]},
        "assumptions": {"type": "object"},
        "exam": {
            "type": "object",
            "required": ["start", "reading_min", "writing_min"],
            "properties": {
                "reading_min": {"type": "integer", "minimum": 0}, "writing_min": {"type": "integer", "minimum": 1},
                "total_marks": NUM, "minutes_per_mark": NUM,
                "venue": {"type": ["string", "null"]}, "seat": {"type": ["string", "integer", "null"]},
                "conditions": STR, "materials": STRINGS, "notes_sheet": {"type": ["string", "null"]},
                "scope": {"type": ["string", "null"]}, "format": {"type": ["string", "null"]},
            },
        },
        "sources": {"type": "object"},
        "onenote": {"type": "object"},
        "references": STRINGS,
        "notation": {"type": "array", "items": {"type": "object", "required": ["write"]}},
        "share": {"type": "object"},
    },
}
# A unit code: any university's (BIOL1007, FIT1045, COMP1511, 6.006), letters, digits, '.', '_' or '-', up to 16.
# Codes name files and links, so no spaces (write CS 101 as CS101). UNIT_CODE_PATTERN sets a stricter one.
CODE = re.compile(os.environ.get("UNIT_CODE_PATTERN", r"^[A-Za-z0-9][A-Za-z0-9._-]{1,15}$"))

# What an optional field means when it is left out. load_units fills these in, so the scripts can read every
# field here directly and a config with only the required fields still runs (tests/test_minimal_config.py).
DEFAULTS = {"session": "", "confidence": 3}
EXAM_DEFAULTS = {"venue": "", "seat": None, "conditions": "", "materials": [], "notes_sheet": None,
                 "scope": "", "format": ""}


def with_defaults(u: dict) -> dict:
    """The unit with every optional field present (a copy of each default, so units never share a list)."""
    for k, v in DEFAULTS.items():
        u.setdefault(k, v)
    for k, v in EXAM_DEFAULTS.items():
        if u["exam"].get(k) is None and v is not None:
            u["exam"][k] = list(v) if isinstance(v, list) else v
        u["exam"].setdefault(k, v)
    return u


def problems(u: dict) -> list[str]:
    """What is wrong with one unit config ([] if nothing)."""
    out = errors(u, UNIT, "unit")
    if isinstance(u.get("code"), str) and not CODE.match(u["code"]):
        out.append(f"unit.code: {u['code']!r} isn't a unit code (letters, digits, '.', '_' or '-', no spaces, "
                   "like BIOL1007 or FIT1045)")
    ex = u.get("exam") if isinstance(u.get("exam"), dict) else {}
    if "start" in ex:
        try:
            datetime.fromisoformat(str(ex["start"]))
        except ValueError:
            out.append(f"unit.exam.start: {ex['start']!r} is not a date and time like 2027-06-14T09:00")
    for kind, globs in (u.get("sources") or {}).items() if isinstance(u.get("sources"), dict) else []:
        if not (isinstance(globs, list) and all(isinstance(g, str) for g in globs)):
            out.append(f"unit.sources.{kind}: expected a list of globs")
    return [p.replace("unit.", "", 1).replace("unit:", "(top level):", 1) for p in out]
