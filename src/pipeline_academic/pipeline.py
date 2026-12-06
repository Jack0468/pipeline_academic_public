"""One command for everything a front end needs (docs/FRONTEND_OPTIONS.md; the start of REFACTOR_PLAN R4).

    python scripts/pipeline.py doctor     is everything set up? each problem with its fix, in plain words
    python scripts/pipeline.py status     units, days to each exam, knowledge gaps, the next study blocks
    python scripts/pipeline.py refresh    the zero-AI daily steps: marks, plan, vault pages, pacing, links, gaps;
                                          with Google Calendar, Canvas or annotated notes set up, those too
    python scripts/pipeline.py mark       mark new scanned attempts (recall and practice; uses AI)
    python scripts/pipeline.py refresh-marks   re-read your results and rewrite the marks page (seconds, no AI)
    python scripts/pipeline.py practice --unit ABCD1234    a new mock exam on your gaps (uses AI)
    python scripts/pipeline.py nightly    the AI batch: new recall questions, transcriptions, checks (resumable)
    python scripts/pipeline.py add-unit --code X --name "..." --exam 2027-06-14T09:00 --slides FOLDER
                                          a new unit without writing its config by hand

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
from datetime import datetime, timedelta
from pathlib import Path

from pipeline_academic import outcome

REFRESH = ["marks", "plan_study", "scaffold_vault", "pace_recall", "link_slides", "link_tutorials", "knowledge_gaps"]
MARK = ["grade_recall", "grade_practice"]
UNIT_STEPS = {"pace_recall", "link_slides", "link_tutorials", "knowledge_gaps", "grade_recall", "grade_practice"}


# The toolbox: everything else the panel can run, one tool at a time, always for one unit (an allowlist: the panel
# can't run anything not listed here). `ai`: uses your AI backend. `confirm`: asks first (it writes outside the vault).
TOOLS = {
    "recall": dict(script="gen_recall", args=[], ai=True, label="Prepare new lectures",
                   when="After new slides arrive: recall prompts and exam-style problems for each lecture, with "
                        "slide pages."),
    "examples": dict(script="lecture_examples", args=[], ai=True, label="Lecture examples as problems",
                     when="The worked examples in each lecture, as problems to attempt before you look."),
    "handwriting": dict(script="extract_handwriting", args=[], ai=True, label="Transcribe handwritten notes",
                        when="Your scanned or OneNote notes as text the other tools can read."),
    "intel": dict(script="ingest_intel", args=[], ai=True, label="Word on the street",
                  when="Screenshots and messages about the exam, sorted by how much to trust them."),
    "inputs": dict(script="unit_inputs", args=["--brief"], ai=False, label="Check what the pipeline reads",
                   when="Which slides, tutorials and notes are found for the unit, and anything missing or doubled."),
    "handbook": dict(script="build_handbook", args=["--draft"], ai=True, label="Draft the exam handbook",
                     when="Open-book exams: one handbook of methods, formulas and traps, indexed for the exam room."),
    "handbook_pdf": dict(script="build_handbook", args=["--pdf"], ai=False, label="Print the exam handbook",
                         when="The handbook as a PDF with slide figures and an A-Z index (needs pandoc and LaTeX)."),
    "worked": dict(script="worked_examples", args=[], ai=True, label="Worked examples by type",
                   when="One fully worked example per calculation type, checked by a second pass, for the binder."),
    "notes_sheet": dict(script="build_cheatsheet", args=["--draft"], ai=True, label="Draft the notes sheet",
                        when="Restricted exams: condense the handbook to the sheets you are allowed to bring."),
    "notes_sheet_pdf": dict(script="build_cheatsheet", args=["--pdf"], ai=False, label="Print the notes sheet",
                            when="The notes sheet laid out to its page budget as a PDF."),
    "share_preview": dict(script="share_vault", args=["--dry-run"], ai=False, label="Preview sharing with classmates",
                          when="What would be shared with your classmates, and what is held back (nothing is copied)."),
    "share": dict(script="share_vault", args=[], ai=False, confirm=True, label="Share with classmates",
                  when="Copy the shareable study material to the shared folder (never your marks or personal notes)."),
}


TOOLS["planner"] = dict(script="subject_planner", args=[], ai=False, unit=False, label="Plan next year's subjects",
                        when="Which units you can take each semester next year, what each degree requirement still "
                             "needs, and links to each unit's page and outline. No AI; your results stay local.")
TOOLS["outlines"] = dict(script="fetch_unit_outline", args=["--if-missing"], ai=False,
                         label="Get the official unit outlines",
                         when="The unit's outline from your university's site: learning outcomes, assessments and "
                              "the weekly schedule.")
# The panel's modes (docs/PLAN_MODES.md) each tool belongs to: planning (semester planning), study (regular study),
# assignment (assignment help), exam (exam season). Every tool is also reachable from any mode by search.
TOOL_MODES = {
    "planner": ["planning"],
    "recall": ["study", "planning"],
    "examples": ["study"],
    "handwriting": ["study"],
    "intel": ["exam"],
    "inputs": ["planning", "study"],
    "outlines": ["planning"],
    "handbook": ["exam"],
    "handbook_pdf": ["exam"],
    "worked": ["exam"],
    "notes_sheet": ["exam"],
    "notes_sheet_pdf": ["exam"],
    "share_preview": ["study", "exam"],
    "share": ["study", "exam"],
}
MODE_NAMES = {"planning": "Semester planning", "study": "Regular study", "assignment": "Assignment help",
              "exam": "Exam season"}
EXAM_SEASON_DAYS = 28          # exam season from four weeks before the first exam still to come
PLANNING_DAYS = 98             # semester planning while the first exam is more than about 14 weeks away (weeks 1-2)


def tool_list() -> list[dict]:
    """The toolbox for the panel: id, label, when to use it, whether it uses AI or asks first, and its modes."""
    return [{"id": k, "label": t["label"], "when": t["when"], "ai": t["ai"], "confirm": t.get("confirm", False),
             "unit": t.get("unit", True), "modes": TOOL_MODES.get(k, ["study"])} for k, t in TOOLS.items()]


def suggest_mode(units: list[dict]) -> dict:
    """The mode the calendar suggests, and why (the panel opens on it; you can switch). `units` are status rows."""
    ahead = sorted(u["days_to_exam"] for u in units if not u["sat"] and u["days_to_exam"] >= 0)
    if not ahead:
        return {"id": "planning", "reason": "no exams coming up: plan the next semester"}
    first = ahead[0]
    when = "today" if first == 0 else "tomorrow" if first == 1 else f"in {first} days"
    if first <= EXAM_SEASON_DAYS:
        return {"id": "exam", "reason": f"your first exam is {when}"}
    if first > PLANNING_DAYS:
        return {"id": "planning", "reason": f"the semester is starting (first exam {when})"}
    return {"id": "study", "reason": f"teaching weeks (first exam {when})"}


# --- doctor --------------------------------------------------------------------------------------------------

def check(name: str, ok: bool, fix: str = "", level: str = "fail") -> dict:
    return {"check": name, "status": "ok" if ok else level, "fix": "" if ok else fix}


BACKENDS = ("api", "agy", "command", "handoff")


def _package_checks() -> list[dict]:
    out = [check("Python 3.10 or newer", sys.version_info >= (3, 10), "Install Python 3.12 (python.org), then "
                 "run the command again with it.")]
    for mod, what in (("yaml", "pyyaml"), ("openpyxl", "openpyxl"), ("pypdf", "pypdf"), ("dotenv", "python-dotenv")):
        out.append(check(f"package {what}", importlib.util.find_spec(mod) is not None,
                         f"Install it: python -m pip install {what}"))
    out.append(check("optional: PyMuPDF for the printed handbook and notes sheet",
                     importlib.util.find_spec("pymupdf") is not None,
                     'Only the print tools need it (licence GNU AGPL-3.0, see THIRD_PARTY_LICENSES.md): '
                     'python -m pip install -e ".[pdf]"', level="warn"))
    return out


def _unit_config_problems(units: list[Path]) -> list[str]:
    """The unit config files with problems, each with the first one (a file that isn't YAML at all included)."""
    import yaml

    from pipeline_academic import common, unit_config
    bad = []
    for p in units:
        try:
            probs = unit_config.problems(common.load_yaml(p) or {})
        except yaml.YAMLError as e:
            mark = getattr(e, "problem_mark", None)
            probs = [f"not valid YAML{f' (line {mark.line + 1})' if mark else ''}"]
        if probs:
            bad.append(f"{p.name}: {probs[0]}")
    return bad


def _config_checks(paths) -> list[dict]:
    units = sorted((paths.CONFIG / "units").glob("*.yaml"))
    out = [check("your config folder", paths.CONFIG.is_dir(),
                 "Add your first unit (the panel's Add a unit, or `python scripts/pipeline.py add-unit`): it "
                 "makes this folder. To keep your config in your vault instead, set PIPELINE_CONFIG in .env. "
                 f"Looked in: {paths.CONFIG}"),
           check("at least one unit", bool(units),
                 "Add a unit: the panel's Add a unit, or `python scripts/pipeline.py add-unit` (it asks you).")]
    if units:
        bad = _unit_config_problems(units)
        out.append(check("unit configs are valid", not bad, "Fix " + "; ".join(bad[:3])
                         + (f" (and {len(bad) - 3} more)" if len(bad) > 3 else "")))
    out.append(check("your study plan settings", (paths.CONFIG / "study_plan.yaml").exists(),
                     "Optional: without config/study_plan.yaml the planner uses the example's study hours. Copy "
                     "config.example/study_plan.yaml there to choose your own.", level="warn"))
    if units and not any(c["status"] == "fail" for c in out):
        from pipeline_academic import common, marks
        why = marks.results_problem(common.load_yaml(paths.CONFIG / "targets.yaml")
                                    if (paths.CONFIG / "targets.yaml").exists() else {}, common.load_units())
        out.append(check("marks from a results workbook", not why, f"Optional: {why}. Without it the plan gives "
                         "every unit the same weight.", level="warn"))
    return out


def _folder_checks(paths) -> list[dict]:
    from pipeline_academic import settings
    unknown = settings.unknown_in_env()
    return [check("your vault", paths.VAULT.is_dir(), f"Set VAULT_PATH in .env to your Obsidian vault folder. "
                  f"Looked in: {paths.VAULT}"),
            check("your coursework folder", paths.ONEDRIVE_COURSEWORK.is_dir(),
                  "Set ONEDRIVE_COURSEWORK in .env to the folder with one subfolder per unit.", level="warn"),
            check("every name in .env is a setting", not unknown,
                  f"Not settings (a typo?): {', '.join(unknown[:5])}. `python scripts/pipeline.py settings` lists "
                  "them; another tool's keys can stay.", level="warn")]


def _calendar_checks() -> list[dict]:
    """Only when Google Calendar is set up (a login or the OAuth client file): its packages in this Python."""
    from pipeline_academic import gcal_sync
    if not (gcal_sync.TOKEN.exists() or gcal_sync.CLIENT.exists()):
        return []
    missing = gcal_sync.missing_google_packages()
    return [check("Google Calendar packages", not missing, missing[:1].upper() + missing[1:], level="warn")]


def _agy_checks() -> list[dict]:
    found = shutil.which("agy") or shutil.which("agy.exe")
    out = [check("AI: Antigravity CLI", bool(found), "Install the Antigravity CLI and log in (docs/"
                 "GEMINI_SETUP.md), or set GEMINI_BACKEND=api with a key.", level="warn")]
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
    return out


def _ai_checks(backend: str) -> list[dict]:
    if backend not in BACKENDS:
        return [check(f"AI: GEMINI_BACKEND={backend}", False, f"GEMINI_BACKEND must be one of {', '.join(BACKENDS)}: "
                      "fix it in .env (docs/USER_GUIDE.md, section 5).")]
    if backend == "command":
        from pipeline_academic.ai import agents
        try:
            name, cmd = agents.command()
        except RuntimeError as e:
            name, cmd = "agent", [str(e)]
        return [check(f"AI: agent command ({name})", agents.found(), f"Install {cmd[0]} and log in, or set "
                      "AI_AGENT (claude, codex, gemini) or AI_COMMAND in .env (docs/USER_GUIDE.md).", level="warn")]
    if backend == "handoff":
        return [check("AI: hand-off (you paste each task into a chat)", True)]
    if backend == "agy":
        return _agy_checks()
    try:
        has_sdk = importlib.util.find_spec("google.genai") is not None
    except ModuleNotFoundError:
        has_sdk = False
    return [check("package google-genai (for the Gemini API)", has_sdk,
                  "Install it: python -m pip install google-genai", level="warn"),
            check("AI: Gemini API key", bool(os.environ.get("GEMINI_API_KEY")),
                  "Put GEMINI_API_KEY in .env (docs/GEMINI_SETUP.md). Without AI, refresh and status still work; "
                  "marking and new practice don't.", level="warn")]


def doctor() -> list[dict]:
    """Setup checks, cheapest first. Never prints a secret or a path's contents, only whether things exist."""
    out = _package_checks()
    if any(c["status"] != "ok" for c in out):
        return out                                    # the rest needs the packages
    from pipeline_academic import paths
    out += _config_checks(paths) + _folder_checks(paths) + _calendar_checks()
    return out + _ai_checks(os.environ.get("GEMINI_BACKEND", "handoff").lower())


# --- status --------------------------------------------------------------------------------------------------

def block_steps(desc: str) -> list[str]:
    """A block's description as its steps: '1) Blurt ... 2) Open the slides ...' -> ['Blurt ...', ...]."""
    parts = [p.strip(" .") for p in re.split(r"(?:^|\s)\d\)\s+", desc) if p.strip(" .")]
    return parts if len(parts) > 1 else ([desc.strip()] if desc.strip() else [])


def week_hours(now: datetime) -> float:
    """Hours of study blocks and reviews planned in the next 7 days."""
    from pipeline_academic import paths
    if not paths.STUDY_ICS.exists():
        return 0.0
    from pipeline_academic.gcal_sync import ics_datetime, parse_ics
    total = 0.0
    for e in parse_ics(paths.STUDY_ICS):
        if "DTSTART" in e and "DTEND" in e and not e.get("SUMMARY", "").startswith("EXAM"):
            s, x = ics_datetime(e, "DTSTART"), ics_datetime(e, "DTEND")
            if now <= s < now + timedelta(days=7):
                total += (x - s).total_seconds() / 3600
    return round(total, 1)


def retests(u: dict, now: datetime, days: int = 3) -> list[dict]:
    """Tonight's re-tests for a unit: the 'Re-test tonight' items of its recall checks from the last `days` days."""
    from pipeline_academic import common, paths
    from pipeline_academic.vault.markdown import front_matter
    out = []
    for p in sorted(common.unit_path(u, "recall_checks").glob("*.md")):
        md = p.read_text("utf-8")
        fm = front_matter(md)
        try:
            age = (now.date() - datetime.fromisoformat(str(fm.get("attempt_date", ""))).date()).days
        except ValueError:
            continue
        items = []
        for x in common.md_section(md, "Re-test tonight").splitlines():
            x = x.strip().lstrip("-* ").strip()
            if not x or x.lower() == "none":
                continue
            parts = [q for q in re.split(r"\s*(?:,|\band\b)\s*", x) if q]     # "2, 3" is two re-tests
            items += parts if all(len(q) <= 12 for q in parts) else [x]
        if 0 <= age <= days and items:
            out.append({"lecture": fm.get("lecture", ""), "items": items[:6],
                        "note": p.relative_to(paths.VAULT).as_posix()})
    return out


def tasks_of(u: dict, now: datetime) -> tuple[list[dict], list[dict]]:
    """The unit's open assignments (due date, AI rule, gear) and its quizzes, with whether the quiz checker may
    run now (after the quiz closes, or while open only when its rules allow AI)."""
    from pipeline_academic import assignments
    out = [{"name": a["name"], "slug": a["slug"], "due": a["due"].isoformat(timespec="minutes"),
            "days_left": a["days_left"], "ai": a["ai"], "gear": a["gear"]}
           for a in assignments.load(u, now=now) if a["due"] > now]
    quizzes = [{"name": q["name"], "slug": q["slug"], "closes": q["closes"].isoformat(timespec="minutes"),
                "open": q["open"], "ai": q["ai"], "check_now": not q["open"] or q["ai"] == "allowed"}
               for q in assignments.load_quizzes(u, now=now)]
    return out, quizzes


def recall_notes(u: dict) -> dict[str, str]:
    """Each lecture's recall note, by label (for the panel's lecture chips)."""
    from pipeline_academic import common, paths
    d = common.unit_path(u, "recall")
    return {p.stem.split("_", 1)[1]: p.relative_to(paths.VAULT).as_posix()
            for p in sorted(d.glob(f"{u['code']}_L*.md"))} if d.is_dir() else {}


def upcoming_blocks(now: datetime, limit: int = 5) -> list[dict]:
    """The next study blocks from out/calendar/study_plan.ics (plan_study.py)."""
    from pipeline_academic import paths
    if not paths.STUDY_ICS.exists():
        return []

    from pipeline_academic.common import TZ
    from pipeline_academic.gcal_sync import ics_datetime, parse_ics
    out = []
    for e in parse_ics(paths.STUDY_ICS):
        if "DTSTART" not in e or "DTEND" not in e or e.get("SUMMARY", "").startswith("EXAM"):
            continue
        start, end = ics_datetime(e, "DTSTART").astimezone(TZ), ics_datetime(e, "DTEND").astimezone(TZ)
        if end > now:
            out.append({"title": e.get("SUMMARY", ""), "start": start.isoformat(timespec="minutes"),
                        "end": end.isoformat(timespec="minutes"), "steps": block_steps(e.get("DESCRIPTION", ""))})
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
            row["recall_notes"] = recall_notes(u)
            row["retests"] = retests(u, now)
            row["assignments"], row["quizzes"] = tasks_of(u, now)
        units.append(row)
    return {"now": now.isoformat(timespec="minutes"), "units": units, "next_blocks": upcoming_blocks(now),
            "week_hours": week_hours(now), "tools": tool_list(), "suggested_mode": suggest_mode(units),
            "modes": MODE_NAMES}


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


def run_script(script: str, args: list[str], echo: bool = True, tee: Path | None = None) -> tuple[int, list[str]]:
    """One step as `python -m pipeline_academic <step>` (works from the repo and from an installed package), its
    output passed through as it comes (and appended to `tee`). -> (exit code, its STOPPED and FAIL lines)."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8",
               PYTHONPATH=os.pathsep.join(p for p in (str(PKG_ROOT), os.environ.get("PYTHONPATH", "")) if p))
    out, notes = (sys.stdout if echo else sys.stderr), []
    with subprocess.Popen([sys.executable, "-m", "pipeline_academic", script, *args], cwd=PKG_ROOT.parent,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                          errors="replace", env=env) as p:
        log = open(tee, "a", encoding="utf-8") if tee else None
        for line in p.stdout:
            out.write(line)
            out.flush()
            if log:
                log.write(line)
            if NOTE.match(line):
                notes.append(line.strip())
        if log:
            log.close()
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
    """The overall outcome of the steps, the lines that explain it, the hand-off folder if one is waiting, and
    warnings: an optional step (soft: Google Calendar, Canvas, outlines) that didn't finish doesn't fail the run."""
    # an optional step's own FAIL lines count too: some report a failed unit and still exit 0
    warnings = [n for r in results if r.get("soft") and (r["code"] != 0 or r["notes"])
                for n in (r["notes"] or [f"{r['step']} didn't finish (optional: the rest ran)"])]
    results = [r for r in results if not r.get("soft")]
    worst = outcome.worst([r["code"] for r in results])
    notes = [n for r in results if r["code"] != 0 for n in r["notes"]]
    if worst != outcome.DONE and not notes:
        notes = [f"{r['step']} {r['outcome']} (exit {r['code']}): see the log above"
                 for r in results if r["code"] != 0]
    handoff = next((m.group(1) for n in notes for m in [HANDOFF.search(n)] if m), None)
    return {"outcome": outcome.name(worst), "message": notes[:5], "handoff": handoff, "code": worst,
            "warnings": warnings[:5]}


GCAL_RELOGIN = ("Google Calendar busy times weren't refreshed (usually the login expired; it lasts 7 days in "
                "testing mode): the plan used the last saved ones and your calendar wasn't updated. Log in again: "
                "python scripts/gcal_sync.py auth --discover --events")


def google_linked() -> bool:
    from pipeline_academic import gcal_sync
    return gcal_sync.TOKEN.exists()


def uses_source(kind: str) -> bool:
    """Does any unit list sources of this kind (annotated_svg, ...)?"""
    from pipeline_academic.common import load_units
    return any((u.get("sources") or {}).get(kind) for u in load_units())


def run_refresh(unit_args: list[str], runner=None, echo: bool = True) -> list[dict]:
    """Everything a refresh does, in order. The optional steps run only when set up, and are soft: Google busy
    times first (so the plan avoids them), the unit outlines, Canvas, annotated notes, then the core steps, then
    the push of the new plan to Google Calendar (skipped when the busy times couldn't be read)."""
    res: list[dict] = []

    def go(script: str, args: list[str], soft: bool = False) -> dict:
        r = run_steps([(script, args)], runner=runner, echo=echo)[0]
        r["soft"] = soft
        res.append(r)
        return r
    linked = google_linked()
    busy_ok = linked and go("gcal_sync", ["busy"], soft=True)["code"] == 0
    if linked and not busy_ok:
        res[-1]["notes"] = [GCAL_RELOGIN]
    if os.environ.get("UNIT_OUTLINE_URL", "").strip():
        go("fetch_unit_outline", ["--if-missing", *unit_args], soft=True)
    if os.environ.get("CANVAS_TOKEN", "").strip():
        go("canvas_sync", unit_args, soft=True)
    if uses_source("annotated_svg"):
        go("svg_notes_to_pdf", unit_args, soft=True)
    for s in REFRESH:
        go(s, unit_args if s in UNIT_STEPS else [])
    if busy_ok:
        go("gcal_sync", ["push"], soft=True)
    return res


NIGHTLY_UNIT = ["gen_recall", "lecture_examples", "extract_handwriting", "grade_recall", "grade_practice",
                "ingest_intel"]                  # mock exams: on request only (practice)
NIGHTLY_AFTER = ["pace_recall", "link_slides", "link_tutorials"]   # zero AI: times and links for what was made


def run_nightly(codes: list[str], runner=None, echo: bool = True) -> list[dict]:
    """The AI batch, unit by unit in exam order. A quota stop or a waiting hand-off ends the AI part (finished work
    is kept; the next run resumes); the zero-AI steps after it still run."""
    res: list[dict] = []

    def go(script: str, args: list[str], soft: bool = False) -> dict:
        r = run_steps([(script, args)], runner=runner, echo=echo)[0]
        r["soft"] = soft
        res.append(r)
        return r
    if sys.platform == "win32" and uses_onenote_attempts():
        go("export_onenote", ["--attempts-only"], soft=True)    # changed attempt pages only (Windows OneNote)
    stopped = False
    for code in codes:
        for s in NIGHTLY_UNIT:
            if go(s, ["--unit", code])["code"] == outcome.STOPPED:
                stopped = True
                break
        if stopped:
            break
    for s in NIGHTLY_AFTER:
        go(s, [])
    return res


def uses_onenote_attempts() -> bool:
    from pipeline_academic.common import load_units
    return any((u.get("onenote") or {}).get("attempt_sections") for u in load_units())


def nightly_units(only: list[str] | None) -> list[str]:
    """The units whose exam is still to come, in exam order (sat units are frozen)."""
    from pipeline_academic.common import exam_over, load_units
    return [u["code"] for u in load_units(only) if not exam_over(u)]


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:] if argv is None else argv
    if args[:1] == ["init"]:                         # guided first setup (init_wizard.py)
        from pipeline_academic import init_wizard
        return init_wizard.main(args[1:])
    if args[:1] == ["add-unit"]:                     # its own questions (add_unit.py)
        from pipeline_academic import add_unit
        return add_unit.main(args[1:])
    if args[:1] == ["settings"]:                     # every setting (settings.REGISTRY)
        from pipeline_academic import settings
        return settings.main(args[1:])
    ap = argparse.ArgumentParser(prog="pipeline", description=__doc__.split("\n\n")[0],
                                 epilog="Also: init (guided first setup), add-unit (add a unit; with no options "
                                        "it asks you) and settings (every setting, and whether it is set).")
    ap.add_argument("command", choices=["doctor", "status", "refresh", "refresh-marks", "mark", "practice",
                                        "nightly", "tool", "assignment", "gear", "quiz"])
    ap.add_argument("name", nargs="?", help="with tool: which one (pipeline.py status --json lists them)")
    ap.add_argument("--assignment", help="with assignment or gear: the assignment (its slug)")
    ap.add_argument("--to", type=int, choices=(1, 2), help="with gear: 1 (hints) or 2 (full help, if allowed)")
    ap.add_argument("--quiz", help="with quiz: the quiz (its slug)")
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
        if a.command in ("assignment", "gear") and not (a.unit and a.assignment):
            ap.error(f"{a.command} needs --unit CODE and --assignment SLUG")
        if a.command == "quiz" and not (a.unit and a.quiz):
            ap.error("quiz needs --unit CODE and --quiz SLUG")
        if a.command == "practice" and not a.unit:
            ap.error("practice needs --unit CODE (one new mock for that unit)")
        if a.command == "tool" and (a.name not in TOOLS or (TOOLS[a.name].get("unit", True) and not a.unit)):
            ap.error(f"tool needs one of {', '.join(TOOLS)} and, for a unit's tool, --unit CODE")
        from pipeline_academic import paths
        before = note_times(paths.VAULT)
        if a.command == "refresh":
            res = run_refresh(unit_args, echo=not a.json)
        elif a.command == "nightly":
            paths.LOG_DIR.mkdir(parents=True, exist_ok=True)
            tee = paths.LOG_DIR / f"nightly_{datetime.now():%Y-%m-%d}.log"
            res = run_nightly(nightly_units(a.unit), echo=not a.json,
                              runner=lambda s, args: run_script(s, args, not a.json, tee))
        else:
            task = ["--assignment", a.assignment or ""]
            steps = {"mark": [(s, unit_args) for s in MARK], "refresh-marks": [("marks", [])],
                     "assignment": [("assignment_help", unit_args + task)],
                     "gear": [("assignments", unit_args + task + ["--gear", str(a.to or 1)])],
                     "quiz": [("quiz_check", unit_args + ["--quiz", a.quiz or ""])],
                     "practice": [("gen_practice_exam", unit_args)],
                     "tool": [(TOOLS[a.name]["script"], TOOLS[a.name]["args"] + unit_args)] if a.name in TOOLS
                     else []}[a.command]
            res = run_steps(steps, echo=not a.json)
        result = {"steps": res}
        result["changed"] = changed_notes(before, note_times(paths.VAULT))
        result.update(summarise(result["steps"]))
        ok = result["outcome"] == "done"
        if not a.json and not ok:
            print(f"\n{a.command}: {result['outcome']}." + "".join(f"\n  {m}" for m in result["message"]))
        if not a.json and result.get("warnings"):
            print("\nNote:" + "".join(f"\n  {w}" for w in result["warnings"]))
    if a.json:
        print(json.dumps({"command": a.command, "ok": ok, **result}, ensure_ascii=False))
    # 0 done, 1 failed, 2 stopped (quota or a waiting hand-off: run it again later)
    return result.get("code", 0 if ok else 1)


if __name__ == "__main__":
    sys.exit(main())
