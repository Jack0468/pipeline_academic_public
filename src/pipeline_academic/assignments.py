"""Assignment and quiz configuration, file discovery, and gear state (no AI).

Usage:
    python -m pipeline_academic.assignments --unit ABCD1003 --list
    python -m pipeline_academic.assignments --unit ABCD1003 --assignment lab_report_2 --gear 2
"""
from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from datetime import datetime
from pathlib import Path

from pipeline_academic import fsutil, outcome
from pipeline_academic.common import STATE, TZ, expand, load_units, natural_key, parse_iso, unit_dir

TEXT_SUFFIXES = {
    ".md", ".txt", ".py", ".tex", ".m", ".r", ".csv", ".tsv",
    ".json", ".yaml", ".yml", ".c", ".cpp", ".h", ".java",
    ".js", ".ts", ".html", ".xml", ".log",
}


class GearRefused(ValueError):
    """Raised when gear 2 is requested for an assignment whose rules do not allow AI."""


def slugify(name: str) -> str:
    """Normalise an assignment or quiz name to a lowercase underscore slug."""
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def _now(now: datetime | None) -> datetime:
    """Return `now` normalised to common.TZ, or the current time in common.TZ."""
    if now is None:
        return datetime.now(TZ)
    return now.replace(tzinfo=TZ) if now.tzinfo is None else now.astimezone(TZ)


def _parse_dt(value: object) -> datetime:
    """Parse an ISO date-time (or YAML datetime/date) into an aware datetime in common.TZ."""
    dt = value if isinstance(value, datetime) else parse_iso(str(value))
    return dt.replace(tzinfo=TZ) if dt.tzinfo is None else dt.astimezone(TZ)


def _state_path() -> Path:
    """Location of the assignment gear state file."""
    return STATE / "assignments.json"


def _read_state() -> dict[str, dict]:
    """Read the persisted assignment gear state, or {} when absent."""
    p = _state_path()
    return json.loads(p.read_text("utf-8")) if p.exists() else {}


def _write_state(data: dict[str, dict]) -> None:
    """Persist the assignment gear state atomically."""
    p = _state_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    fsutil.atomic_write_text(p, json.dumps(data, indent=2) + "\n")


def _glob_files(u: dict, pattern: str | list[str] | None) -> list[Path]:
    """Resolve one or more globs under the unit's coursework folder, sorted naturally."""
    if not pattern:
        return []
    patterns = [pattern] if isinstance(pattern, str) else list(pattern)
    base = unit_dir(u)
    seen, out = set(), []
    for pat in patterns:
        for match in glob.glob(str(base / expand(pat)), recursive=True):
            p = Path(match)
            if p.is_file() and p not in seen:
                seen.add(p)
                out.append(p)
    return sorted(out, key=natural_key)


def _glob_base(u: dict, pattern: str) -> Path:
    """Return the directory prefix before the first wildcard in a coursework glob."""
    parts = []
    for part in Path(expand(pattern)).parts:
        if any(c in part for c in "*?["):
            break
        parts.append(part)
    base = unit_dir(u)
    return base.joinpath(*parts) if parts else base


def split_inputs(paths: list[Path], label: str) -> tuple[list[Path], list[str]]:
    """Separate binary attachments (PDFs, images) from plain-text files read as context blocks."""
    attachments, texts = [], []
    for p in paths:
        if p.suffix.lower() in TEXT_SUFFIXES:
            content = p.read_text("utf-8", errors="replace").strip()
            texts.append(f"{label} ({p.name}):\n\n{content}")
        else:
            attachments.append(p)
    return attachments, texts


def load(u: dict, now: datetime | None = None) -> list[dict]:
    """Load a unit's configured assignments with due dates, files, and active gear state."""
    cur = _now(now)
    state = _read_state()
    code = str(u["code"]).upper()
    out = []
    for item in u.get("assignments") or []:
        name = str(item["name"])
        slug = slugify(name)
        due = _parse_dt(item["due"])
        working_glob = item.get("working") or f"assignments/{slug}/working/*"
        entry = state.get(f"{code}:{slug}") or {}
        gear = 2 if entry.get("gear") == 2 else 1
        out.append({
            "name": name,
            "slug": slug,
            "due": due,
            "days_left": (due - cur).days,
            "ai": str(item.get("ai") or "unknown"),
            "brief": _glob_files(u, item.get("brief")),
            "working": _glob_files(u, working_glob),
            "gear": gear,
            "gear2_since": entry.get("since") if gear == 2 else None,
        })
    return out


def open_assignments(units: list[dict], now: datetime | None = None) -> list[dict]:
    """Return every not-yet-due assignment across the given units, tagged with `unit`, sorted by due date."""
    cur = _now(now)
    items = []
    for u in units:
        for a in load(u, now=cur):
            if cur < a["due"]:
                items.append({**a, "unit": u["code"]})
    return sorted(items, key=lambda a: (a["due"], a["unit"], a["slug"]))


def find_assignment(u: dict, slug: str, now: datetime | None = None) -> dict | None:
    """Find a unit's assignment by slug (accepts exact slug or raw name)."""
    target = slugify(slug)
    return next((a for a in load(u, now=now) if a["slug"] in (slug, target)), None)


def working_dir(u: dict, slug: str) -> Path:
    """Directory where the student should place working files for an assignment."""
    target = slugify(slug)
    for item in u.get("assignments") or []:
        if slugify(str(item["name"])) == target:
            pattern = item.get("working") or f"assignments/{target}/working/*"
            return _glob_base(u, pattern)
    return unit_dir(u) / "assignments" / target / "working"


def set_gear(u: dict, slug: str, gear: int, now: datetime | None = None) -> str:
    """Switch an assignment to gear 1 or gear 2 and return one status sentence for the student."""
    if gear not in (1, 2):
        raise ValueError(f"gear must be 1 or 2, got {gear!r}")
    cur = _now(now)
    a = find_assignment(u, slug, now=cur)
    if a is None:
        raise ValueError(f"{u['code']}: no assignment matching {slug!r}")
    key = f"{str(u['code']).upper()}:{a['slug']}"
    state = _read_state()
    if gear == 1:
        state.pop(key, None)
        _write_state(state)
        return f"{u['code']} {a['name']}: switched to gear 1 (hints mode)."
    if a["ai"] == "not allowed":
        raise GearRefused(
            f"{a['name']}: its rules don't allow AI: gear 2 stays off; gear 1 hints only explain the course content."
        )
    if a["ai"] != "allowed":
        raise GearRefused(
            f"{a['name']}: AI rules are not confirmed; check the assignment's rules and set `ai: allowed` "
            "in the unit config if they allow AI."
        )
    existing = state.get(key) or {}
    since = existing.get("since") if existing.get("gear") == 2 and existing.get("since") else cur.isoformat(
        timespec="seconds"
    )
    state[key] = {"gear": 2, "since": since}
    _write_state(state)
    return f"{u['code']} {a['name']}: switched to gear 2 (finishing mode) since {since}."


def load_quizzes(u: dict, now: datetime | None = None) -> list[dict]:
    """Load a unit's configured quizzes with close time, AI rule, files, and open status."""
    cur = _now(now)
    out = []
    for item in u.get("quizzes") or []:
        name = str(item["name"])
        slug = slugify(name)
        closes = _parse_dt(item["closes"])
        files_glob = item.get("files") or f"quizzes/{slug}/*"
        out.append({
            "name": name,
            "slug": slug,
            "closes": closes,
            "ai": str(item.get("ai") or "unknown"),
            "files": _glob_files(u, files_glob),
            "open": cur < closes,
        })
    return out


def find_quiz(u: dict, slug: str, now: datetime | None = None) -> dict | None:
    """Find a unit's quiz by slug (accepts exact slug or raw name)."""
    target = slugify(slug)
    return next((q for q in load_quizzes(u, now=now) if q["slug"] in (slug, target)), None)


def quiz_dir(u: dict, slug: str) -> Path:
    """Directory where the student should place files for a quiz."""
    target = slugify(slug)
    for item in u.get("quizzes") or []:
        if slugify(str(item["name"])) == target:
            pattern = item.get("files") or f"quizzes/{target}/*"
            return _glob_base(u, pattern)
    return unit_dir(u) / "quizzes" / target


def _print_list(u: dict, now: datetime) -> None:
    """Print each configured assignment for a unit with due date, days left, AI rule, and gear."""
    items = load(u, now=now)
    if not items:
        print(f"{u['code']}: no assignments configured.")
        return
    for a in items:
        unit_word = "day" if abs(a["days_left"]) == 1 else "days"
        print(
            f"  {a['name']} ({a['slug']}) | due {a['due']:%Y-%m-%d %H:%M} "
            f"({a['days_left']} {unit_word} left) | ai: {a['ai']} | gear {a['gear']}"
        )


def main(argv: list[str] | None = None) -> int:
    """List assignments or switch an assignment's gear. Returns an outcome code."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Inspect assignments and switch gear 1 / gear 2.")
    ap.add_argument("--unit", required=True, help="Unit code (e.g. ABCD1003)")
    ap.add_argument("--list", action="store_true", help="List assignments with due dates, AI rules, and gear")
    ap.add_argument("--assignment", help="Assignment slug")
    ap.add_argument("--gear", type=int, choices=(1, 2), help="Target gear (1 = hints, 2 = finishing)")
    args = ap.parse_args(argv)
    units = load_units([args.unit])
    if not units:
        print(f"FAIL {args.unit}: unit not found in config.", flush=True)
        return outcome.FAILED
    u = units[0]
    cur = datetime.now(TZ)
    if args.gear is not None:
        if not args.assignment:
            print(f"FAIL {u['code']}: --gear requires --assignment SLUG.", flush=True)
            return outcome.FAILED
        try:
            print(set_gear(u, args.assignment, args.gear, now=cur))
        except (GearRefused, ValueError) as e:
            print(f"FAIL {u['code']} {args.assignment}: {e}", flush=True)
            return outcome.FAILED
        return outcome.DONE
    if args.list or args.assignment is None:
        _print_list(u, cur)
        return outcome.DONE
    print(f"FAIL {u['code']}: specify --list or --assignment SLUG --gear {{1,2}}.", flush=True)
    return outcome.FAILED


if __name__ == "__main__":
    sys.exit(main())
