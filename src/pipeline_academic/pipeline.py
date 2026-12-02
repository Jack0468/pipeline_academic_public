"""One command for everything a front end needs (docs/FRONTEND_OPTIONS.md; the start of REFACTOR_PLAN R4).

    python scripts/pipeline.py doctor     is everything set up? each problem with its fix, in plain words
    python scripts/pipeline.py status     units, days to each exam, knowledge gaps, the next study blocks
    python scripts/pipeline.py refresh    the zero-AI daily steps: marks, plan, vault pages, pacing, links, gaps
    python scripts/pipeline.py mark       mark new scanned attempts (recall and practice; uses AI)
    python scripts/pipeline.py practice --unit ABCD1234    a new mock exam on your gaps (uses AI)

Add --json for one machine-readable answer on the last line (the Obsidian plugin reads it); without it the output
is for people. The step commands run the existing scripts, so their behaviour is unchanged.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from pipeline_academic import outcome

REFRESH = ["marks", "plan_study", "scaffold_vault", "pace_recall", "link_slides", "link_tutorials", "knowledge_gaps"]
MARK = ["grade_recall", "grade_practice"]
UNIT_STEPS = {"pace_recall", "link_slides", "link_tutorials", "knowledge_gaps", "grade_recall", "grade_practice"}


# --- doctor --------------------------------------------------------------------------------------------------

def check(name: str, ok: bool, fix: str = "", level: str = "fail") -> dict:
    return {"check": name, "status": "ok" if ok else level, "fix": "" if ok else fix}


def doctor() -> list[dict]:
    """Setup checks, cheapest first. Never prints a secret or a path's contents, only whether things exist."""
    out = [check("Python 3.10 or newer", sys.version_info >= (3, 10), "Install Python 3.12 (python.org), then "
                 "run the command again with it.")]
    for mod, what in (
        ("yaml", "pyyaml"),
        ("openpyxl", "openpyxl"),
        ("pymupdf", "pymupdf"),
        ("dotenv", "python-dotenv"),
    ):
        out.append(check(f"package {what}", importlib.util.find_spec(mod) is not None,
                         f"Install it: python -m pip install {what}"))
    if any(c["status"] != "ok" for c in out):
        return out                                    # the rest needs the packages
    from pipeline_academic import paths
    units = sorted((paths.CONFIG / "units").glob("*.yaml"))
    out.append(check("your config folder", paths.CONFIG.is_dir(),
                     f"Copy config.example to your vault (for example <vault>/_pipeline/config) and set "
                     f"PIPELINE_CONFIG to it in .env. Looked in: {paths.CONFIG}"))
    out.append(check("at least one unit", bool(units),
                     "Add one file per unit to config/units/ (config.example/units/ shows every field)."))
    if units:
        from pipeline_academic import common, unit_config
        bad = [p.name for p in units if unit_config.problems(common.load_yaml(p))]
        out.append(check("unit configs are valid", not bad, "Fix " + ", ".join(bad) + ": run `python scripts/"
                         "pipeline.py status` to see each problem."))
    out.append(check("your vault", paths.VAULT.is_dir(), f"Set VAULT_PATH in .env to your Obsidian vault folder. "
                     f"Looked in: {paths.VAULT}"))
    out.append(check("your coursework folder", paths.ONEDRIVE_COURSEWORK.is_dir(),
                     "Set ONEDRIVE_COURSEWORK in .env to the folder with one subfolder per unit.", level="warn"))
    backend = os.environ.get("GEMINI_BACKEND", "api").lower()
    if backend == "command":
        from pipeline_academic.ai import agents
        try:
            name, cmd = agents.command()
        except RuntimeError as e:
            name, cmd = "agent", [str(e)]
        out.append(check(f"AI: agent command ({name})", agents.found(), f"Install {cmd[0]} and log in, or set "
                         "AI_AGENT (claude, codex, gemini) or AI_COMMAND in .env (docs/USER_GUIDE.md).", level="warn"))
    elif backend == "handoff":
        out.append(check("AI: hand-off (you paste each task into a chat)", True))
    elif backend == "agy":
        found = shutil.which("agy") or shutil.which("agy.exe")
        out.append(check("AI: Antigravity CLI", bool(found), "Install the Antigravity CLI and log in (docs/"
                         "GEMINI_SETUP.md), or set GEMINI_BACKEND=api with a key.", level="warn"))
        if found:
            from pipeline_academic import gemini
            offered = gemini.agy_models()
            out.append(check("AI: agy is logged in and lists its models", offered is not None,
                             "Run `agy` once and log in with your Google account.", level="warn"))
            if offered:
                out.append(check(f"AI: agy offers the model {gemini.AGY_MODEL}", gemini.AGY_MODEL in offered,
                                 f"agy renamed its models: set AGY_MODEL in .env to one of `agy models`, for "
                                 f"example {gemini.agy_fallback(gemini.AGY_MODEL, offered)} (until then the "
                                 f"pipeline uses that one and warns).", level="warn"))
    else:
        out.append(check("AI: Gemini API key", bool(os.environ.get("GEMINI_API_KEY")),
                         "Put GEMINI_API_KEY in .env (docs/GEMINI_SETUP.md). Without AI, refresh and status still "
                         "work; marking and new practice don't.", level="warn"))
    return out


# --- status --------------------------------------------------------------------------------------------------

def upcoming_blocks(now: datetime, limit: int = 5) -> list[dict]:
    """The next study blocks from out/calendar/study_plan.ics (plan_study.py)."""
    from pipeline_academic import paths
    if not paths.STUDY_ICS.exists():
        return []

    from pipeline_academic.common import TZ
    from pipeline_academic.gcal_sync import parse_ics
    out = []
    for e in parse_ics(paths.STUDY_ICS):
        if "DTSTART" not in e or e.get("SUMMARY", "").startswith("EXAM"):
            continue
        start = datetime.strptime(e["DTSTART"], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).astimezone(TZ)
        end = datetime.strptime(e["DTEND"], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).astimezone(TZ)
        if end > now:
            out.append({"title": e.get("SUMMARY", ""), "start": start.isoformat(timespec="minutes"),
                        "end": end.isoformat(timespec="minutes")})
    return sorted(out, key=lambda b: b["start"])[:limit]


def status(now: datetime | None = None) -> dict:
    from pipeline_academic import common, knowledge_gaps, paths
    now = now or datetime.now(common.TZ)
    units = []
    for u in common.load_units():
        sat = common.exam_over(u, now)
        row = {
            "code": u["code"],
            "name": u.get("name", ""),
            "exam": u["exam"]["start_dt"].isoformat(timespec="minutes"),
            "days_to_exam": (u["exam"]["start_dt"].date() - now.date()).days,
            "sat": sat,
        }
        if not sat:
            ev = knowledge_gaps.for_unit(u)
            row["gaps"] = {s: sorted(e.label for e in ev.values() if e.status == s)
                           for s in ("gap", "shaky", "untested", "solid")}
            note = common.unit_path(u, "knowledge_gaps")
            row["gaps_note"] = note.relative_to(paths.VAULT).as_posix() if note.exists() else ""
        units.append(row)
    return {"now": now.isoformat(timespec="minutes"), "units": units, "next_blocks": upcoming_blocks(now)}


# --- steps ---------------------------------------------------------------------------------------------------

def note_times(vault: Path) -> dict[str, float]:
    """{vault-relative path: modified time} of every note (Obsidian's own folders left out)."""
    if not vault.is_dir():
        return {}
    out = {}
    for p in vault.rglob("*.md"):
        rel = p.relative_to(vault)
        if rel.parts[0] not in (".obsidian", ".git", ".trash"):
            out[rel.as_posix()] = p.stat().st_mtime
    return out


def changed_notes(before: dict[str, float], after: dict[str, float], limit: int = 50) -> list[str]:
    """Notes written or changed by a run, newest first (the plugin links them: every action shows its results)."""
    hits = [rel for rel, t in after.items() if before.get(rel) != t]
    return sorted(hits, key=lambda r: -after[r])[:limit]


# Lines a step prints that the student must see in the summary: why it stopped or failed (outcome.py)
NOTE = re.compile(r"^\s*(STOPPED\b.*|FAIL\b.*)$")
HANDOFF = re.compile(r"hand-off written to (.+?): paste")
PKG_ROOT = Path(__file__).resolve().parents[1]           # the folder holding the package (src/ in the repo)


def run_script(script: str, args: list[str], echo: bool = True) -> tuple[int, list[str]]:
    """One step as `python -m pipeline_academic <step>` (works from the repo and from an installed package), its
    output passed through as it comes. -> (exit code, its STOPPED and FAIL lines)."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8",
               PYTHONPATH=os.pathsep.join(p for p in (str(PKG_ROOT), os.environ.get("PYTHONPATH", "")) if p))
    out, notes = (sys.stdout if echo else sys.stderr), []
    with subprocess.Popen([sys.executable, "-m", "pipeline_academic", script, *args], cwd=PKG_ROOT.parent,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                          errors="replace", env=env) as p:
        for line in p.stdout:
            out.write(line)
            out.flush()
            if NOTE.match(line):
                notes.append(line.strip())
    return p.returncode, notes


def run_steps(steps: list[tuple[str, list[str]]], runner=None, echo=True) -> list[dict]:
    """Run each step in turn; one failing step doesn't stop the others. -> [{step, ok, code, outcome, notes}].
    A runner returns its exit code, or (exit code, notes)."""
    runner = runner or (lambda script, args: run_script(script, args, echo))
    results = []
    for script, args in steps:
        print(f"== {script}", flush=True, file=sys.stdout if echo else sys.stderr)   # --json: progress on stderr
        res = runner(script, args)
        code, notes = res if isinstance(res, tuple) else (res, [])
        results.append({"step": script, "ok": code == 0, "code": code, "outcome": outcome.name(code),
                        "notes": notes})
    return results


def summarise(results: list[dict]) -> dict:
    """The overall outcome of the steps, the lines that explain it, and the hand-off folder if one is waiting."""
    worst = outcome.worst([r["code"] for r in results])
    notes = [n for r in results if r["code"] != 0 for n in r["notes"]]
    if worst != outcome.DONE and not notes:
        notes = [f"{r['step']} {r['outcome']} (exit {r['code']}): see the log above"
                 for r in results if r["code"] != 0]
    handoff = next((m.group(1) for n in notes for m in [HANDOFF.search(n)] if m), None)
    return {"outcome": outcome.name(worst), "message": notes[:5], "handoff": handoff, "code": worst}


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="pipeline", description=__doc__.split("\n\n")[0])
    ap.add_argument("command", choices=["doctor", "status", "refresh", "mark", "practice"])
    ap.add_argument("--unit", nargs="*", help="limit to these unit codes")
    ap.add_argument("--json", action="store_true", help="one JSON answer on the last line")
    a = ap.parse_args(argv)
    unit_args = ["--unit", *a.unit] if a.unit else []
    if a.command == "doctor":
        result = {"checks": doctor()}
        ok = all(c["status"] != "fail" for c in result["checks"])
        if not a.json:
            for c in result["checks"]:
                print(f"  {c['status']:<4} {c['check']}" + (f": {c['fix']}" if c["fix"] else ""))
    elif a.command == "status":
        result, ok = status(), True
        if not a.json:
            for u in result["units"]:
                line = f"  {u['code']} {u['name']}: exam in {u['days_to_exam']} day(s)"
                if u["sat"]:
                    line = f"  {u['code']} {u['name']}: exam sat"
                elif u.get("gaps"):
                    line += f"; gaps {', '.join(u['gaps']['gap']) or 'none'}; untested {len(u['gaps']['untested'])}"
                print(line)
            for b in result["next_blocks"]:
                print(f"  next: {b['start'][:16].replace('T', ' ')} {b['title']}")
    else:
        if a.command == "practice" and not a.unit:
            ap.error("practice needs --unit CODE (one new mock for that unit)")
        steps = {"refresh": [(s, unit_args if s in UNIT_STEPS else []) for s in REFRESH],
                 "mark": [(s, unit_args) for s in MARK],
                 "practice": [("gen_practice_exam", unit_args)]}[a.command]
        from pipeline_academic import paths
        before = note_times(paths.VAULT)
        result = {"steps": run_steps(steps, echo=not a.json)}
        result["changed"] = changed_notes(before, note_times(paths.VAULT))
        result.update(summarise(result["steps"]))
        ok = result["outcome"] == "done"
        if not a.json and not ok:
            print(f"\n{a.command}: {result['outcome']}." + "".join(f"\n  {m}" for m in result["message"]))
    if a.json:
        print(json.dumps({"command": a.command, "ok": ok, **result}, ensure_ascii=False))
    # 0 done, 1 failed, 2 stopped (quota or a waiting hand-off: run it again later)
    return result.get("code", 0 if ok else 1)


if __name__ == "__main__":
    sys.exit(main())
