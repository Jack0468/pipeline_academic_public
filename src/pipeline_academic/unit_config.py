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
STR_OR_NULL = {"type": ["string", "null"]}
AI_RULE = {"enum": ["allowed", "not allowed", "unknown"]}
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
                "venue": STR_OR_NULL, "seat": {"type": ["string", "integer", "null"]},
                "conditions": STR, "materials": STRINGS, "notes_sheet": STR_OR_NULL,
                "scope": STR_OR_NULL, "format": STR_OR_NULL,
            },
        },
        "sources": {"type": "object"},
        "onenote": {"type": "object"},
        "references": STRINGS,
        "notation": {"type": "array", "items": {"type": "object", "required": ["write"]}},
        "share": {"type": "object"},
        "assignments": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["name", "due"],
                "properties": {
                    "name": STR, "ai": AI_RULE, "brief": STR_OR_NULL, "working": STR_OR_NULL,
                },
            },
        },
        "quizzes": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["name", "closes"],
                "properties": {
                    "name": STR, "ai": AI_RULE, "files": STR_OR_NULL,
                },
            },
        },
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


def _valid_iso(value: object) -> bool:
    """True when value parses as an ISO date or date-time."""
    s = str(value)
    try:
        datetime.fromisoformat(s[:-1] + "+00:00" if s.endswith(("Z", "z")) else s)
        return True
    except ValueError:
        return False


def _date_problems(u: dict, key: str, field: str, example: str) -> list[str]:
    """Validate ISO date-time fields inside a list of config entries (assignments or quizzes)."""
    items = u.get(key)
    if not isinstance(items, list):
        return []
    out = []
    for i, item in enumerate(items):
        if isinstance(item, dict) and field in item and not _valid_iso(item[field]):
            out.append(f"unit.{key}[{i}].{field}: {item[field]!r} is not a date and time like {example}")
    return out


def problems(u: dict) -> list[str]:
    """What is wrong with one unit config ([] if nothing)."""
    out = errors(u, UNIT, "unit")
    if isinstance(u.get("code"), str) and not CODE.match(u["code"]):
        out.append(f"unit.code: {u['code']!r} isn't a unit code (letters, digits, '.', '_' or '-', no spaces, "
                   "like BIOL1007 or FIT1045)")
    ex = u.get("exam") if isinstance(u.get("exam"), dict) else {}
    if "start" in ex and not _valid_iso(ex["start"]):
        out.append(f"unit.exam.start: {ex['start']!r} is not a date and time like 2027-06-14T09:00")
    out += _date_problems(u, "assignments", "due", "2027-04-10T23:59")
    out += _date_problems(u, "quizzes", "closes", "2027-03-28T23:59")
    for kind, globs in (u.get("sources") or {}).items() if isinstance(u.get("sources"), dict) else []:
        if not (isinstance(globs, list) and all(isinstance(g, str) for g in globs)):
            out.append(f"unit.sources.{kind}: expected a list of globs")
    return [p.replace("unit.", "", 1).replace("unit:", "(top level):", 1) for p in out]
