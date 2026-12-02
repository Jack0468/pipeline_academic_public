"""Machine settings from the environment, loaded once and explicitly by a command's entry point, never on import
(docs/REFACTOR_PLAN.md, R1).

load_env() reads `.env` in the repo, then a second file if PIPELINE_EXTRA_ENV names one (a key file shared with other
tools); a variable already set in the environment wins, as before. REGISTRY below declares every setting: .env.example
is generated from it (`python scripts/pipeline.py settings --env-example`), doctor warns about a name in .env that
isn't one (a typo), and `python scripts/pipeline.py settings` lists them.

The command shims in scripts/ and `python -m pipeline_academic` call start() first (load_env, then the run log), so
paths.py sees the values when it is imported. Importing the package as a library
(the tests, another tool) reads no `.env` at all: set the variables yourself.

The locations themselves are the constants in paths.py (VAULT_PATH, ONEDRIVE_COURSEWORK, PIPELINE_CONFIG, ...), read
from the environment when paths.py is first imported. A settings object passed to each command was planned (R4) and
deferred on 2026-12-02: see docs/REFACTOR_PLAN.md.
"""
from __future__ import annotations

import os
import re
import textwrap
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ENV_FILES = [REPO / ".env"]
# Where the author keeps a key file shared with other tools; used only when PIPELINE_EXTRA_ENV isn't set at all
# (set it to an empty value for none).
LEGACY_EXTRA_ENV = REPO.parent / "my_ai_skills" / "my_ai_skills" / ".env"
_loaded = False


@dataclass(frozen=True)
class Var:
    name: str
    group: str
    default: str            # what applies when it isn't set, in words
    help: str
    example: str | None = None      # written uncommented in .env.example (most students set it); None: commented out


GROUPS = ["Your folders", "AI", "Your university", "Google Calendar", "Canvas", "Sharing with classmates", "Advanced"]
REGISTRY = [
    Var("VAULT_PATH", "Your folders", "academic_vault next to this folder", "Your Obsidian vault.", ""),
    Var("ONEDRIVE_COURSEWORK", "Your folders", ".UNI-COURSEWORK in your work or school OneDrive",
        "The folder with one subfolder per unit (slides, tutorials, your scans). Any folder works, synced or not.", ""),
    Var("PIPELINE_CONFIG", "Your folders", "config/ in this folder",
        "Your unit configs and settings. Keep them in your vault (for example <vault>/_pipeline/config) so they are "
        "backed up with it."),
    Var("PIPELINE_STATE", "Your folders", "state/ in this folder", "Caches and machine state (safe to delete)."),
    Var("PIPELINE_OUT", "Your folders", "out/ in this folder", "Exports for other programs (the calendar files)."),
    Var("PIPELINE_PRIVATE", "Your folders", "<vault>/_pipeline", "Private pages about you, never shared."),
    Var("PIPELINE_SECRETS", "Your folders", ".secrets/ in this folder", "Your Google Calendar login."),
    Var("GEMINI_BACKEND", "AI", "api",
        "Which AI does the work. handoff: you paste each task into any chat AI (free; the folder it writes says "
        "what to upload). command: an agent program (Claude Code, Codex, Gemini CLI; see AI_AGENT). agy: Google's "
        "Antigravity CLI on an AI Pro subscription. api: a Gemini API key (the free tier allows about 20 calls a "
        "day).", "handoff"),
    Var("AI_AGENT", "AI", "claude", "With command: claude, codex or gemini."),
    Var("AI_COMMAND", "AI", "", "With command: your own agent command line instead of a preset. The task is in "
        "TASK.md in the folder it runs in."),
    Var("AI_TIMEOUT_S", "AI", "1200", "With command: seconds an agent may take for one task."),
    Var("AI_RETRY_WAIT_S", "AI", "30", "Seconds between tries when an AI call fails for a moment."),
    Var("GEMINI_API_KEY", "AI", "", "With api: your key from Google AI Studio."),
    Var("GEMINI_MODEL", "AI", "gemini-3.8-flash", "With api: the model."),
    Var("GEMINI_FALLBACK_MODELS", "AI", "gemini-3.7-flash,gemini-3.6-flash,gemini-3.5-flash",
        "With api: models to try when the first is busy or out of its daily quota."),
    Var("AGY_MODEL", "AI", "gemini-4-neon-medium", "With agy: the model (`agy models` lists them)."),
    Var("AGY_TIMEOUT_S", "AI", "1200", "With agy: seconds one call may take."),
    Var("PIPELINE_STUDENT", "AI", "a university student",
        "Who the AI writes for, in its prompts: for example 'a second-year nursing student at Monash University'. A "
        "unit's own `student:` line wins."),
    Var("PIPELINE_TIMEZONE", "Your university", "Australia/Sydney", "The time zone of your exams and plans."),
    Var("UNIT_OUTLINE_URL", "Your university", "https://www.sydney.edu.au/units/{code}/{year}-{session}-ND-CC",
        "Your university's unit outline page; {code}, {year} and {session} are filled in."),
    Var("UNIT_CODE_PATTERN", "Your university", "letters, digits, '.', '_' or '-', up to 16",
        "A regular expression your unit codes must match, if you want a stricter check."),
    Var("CANVAS_BASE", "Your university", "https://canvas.sydney.edu.au", "Your Canvas address."),
    Var("GCAL_BUSY_CALENDARS", "Google Calendar", "primary",
        "Calendars whose events count as busy, comma-separated (IDs or email addresses)."),
    Var("GCAL_IGNORE_CALENDARS", "Google Calendar", "", "Calendars (name or ID) whose events never count as busy."),
    Var("GCAL_CALENDAR_NAME", "Google Calendar", "Exam study (pipeline)", "The calendar your study plan goes into."),
    Var("GCAL_LONG_EVENT_HOURS", "Google Calendar", "12",
        "An event longer than this is a marker (\"study period\"), not a busy time."),
    Var("CANVAS_TOKEN", "Canvas", "", "Your Canvas access token (Canvas, Account, Settings, New access token). With "
        "it, Update my plan also syncs marks, feedback, announcements and new slides."),
    Var("SHARE_PATH", "Sharing with classmates", "the shared folder in your OneDrive", "Where the share export goes."),
    Var("SHARE_NAME", "Sharing with classmates", "usyd-course-notes", "The shared folder's usual name."),
    Var("SHARE_INBOX", "Sharing with classmates", "_submissions/ in the share", "Classmates' submissions folder."),
    Var("SHARE_BLOCK_PATTERNS", "Sharing with classmates", "",
        "Extra regular expressions that must never be shared (classmates' names), comma-separated."),
    Var("PIPELINE_LOG_LEVEL", "Advanced", "warning",
        "How much of the run log also shows on screen: debug, info, warning (state/logs/pipeline.log has it all)."),
    Var("PIPELINE_PYTHON", "Advanced", "the pipeline_academic conda environment",
        "The Python that refresh.ps1 and nightly_ai.ps1 use (Windows)."),
    Var("PIPELINE_EXTRA_ENV", "Advanced", "none", "A second .env file to read after this one (a key file you share "
        "with other tools)."),
    Var("STUDY_LOOP_RELEASE_URL", "Advanced", "this repository's latest GitHub release",
        "Where install_plugin.py downloads the Obsidian plugin from when it isn't built here."),
    Var("PEER_HOME", "Advanced", "your user folder", "Where the classmates' tool (peer.py) keeps its settings."),
]
# The operating system's own variables, which the code reads too: never flagged as unknown settings
SYSTEM = {"APPDATA", "LOCALAPPDATA", "PYTHONPATH", "XDG_CONFIG_HOME", "USERPROFILE", "HOME", "OneDrive",
          "OneDriveCommercial", "OneDriveConsumer", "ProgramData", "PYTHONIOENCODING", "PYTHONUNBUFFERED"}


def names() -> set[str]:
    return {v.name for v in REGISTRY}


def env_example() -> str:
    """.env.example, from REGISTRY: each group, each setting with what it does and its default."""
    out = ["# Copy this file to .env and fill in what you need. Every setting is optional except your folders.",
           "# Generated from src/pipeline_academic/settings.py: python scripts/pipeline.py settings --env-example",
           "# (`python scripts/pipeline.py settings` lists them all; doctor flags a name here that isn't one)."]
    for g in GROUPS:
        out += ["", f"# --- {g} ---"]
        for v in (x for x in REGISTRY if x.group == g):
            note = v.help + (f" Default: {v.default}." if v.default else "")
            out += ["# " + ln for ln in textwrap.wrap(note, 116)]
            out.append(f"{v.name}={v.example}" if v.example is not None else f"# {v.name}=")
    return "\n".join(out) + "\n"


def table() -> str:
    """Every setting, by group, for `pipeline.py settings`."""
    out = []
    for g in GROUPS:
        out += [f"\n{g}"]
        for v in (x for x in REGISTRY if x.group == g):
            set_now = "set" if os.environ.get(v.name) else "   "
            out.append(f"  {set_now} {v.name:<24} {v.help[:80]}{'...' if len(v.help) > 80 else ''}")
    return "\n".join(out).lstrip("\n") + "\n\n('set' = set now; the values are never shown.)\n"


def unknown_in_env(path: Path = REPO / ".env") -> list[str]:
    """Names in .env that aren't settings (usually a typo). Reads the names only, never the values."""
    if not path.exists():
        return []
    found = re.findall(r"(?m)^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=", path.read_text("utf-8", errors="replace"))
    return sorted({n for n in found if n not in names() and n not in SYSTEM})


def main(argv: list[str] | None = None) -> int:
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:] if argv is None else argv
    print(env_example() if "--env-example" in args else table(), end="")
    return 0


def start() -> list[Path]:
    """What every command's entry point runs first: load .env, then start the run log (runlog.py). -> the .env files
    found."""
    found = load_env()
    from pipeline_academic import runlog
    runlog.setup()
    return found


def load_env() -> list[Path]:
    """Load the .env files once; returns the ones found (never prints their contents)."""
    global _loaded
    if _loaded:
        return []
    from dotenv import load_dotenv
    found = [p for p in ENV_FILES if p.exists()]
    for p in found:
        load_dotenv(p)
    extra = os.environ.get("PIPELINE_EXTRA_ENV")
    extra_path = (Path(extra).expanduser() if extra.strip() else None) if extra is not None else LEGACY_EXTRA_ENV
    if extra_path and extra_path.exists() and extra_path not in found:
        load_dotenv(extra_path)
        found.append(extra_path)
    _loaded = True
    return found
