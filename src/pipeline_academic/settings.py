"""Machine settings from the environment, loaded once and explicitly by a command's entry point, never on import
(docs/REFACTOR_PLAN.md, R1).

load_env() reads `.env` in the repo, then the shared key file in my_ai_skills if there is one; a variable already set
in the environment wins, as before. The command shims in scripts/ and `python -m pipeline_academic` call start() first
(load_env, then the run log), so paths.py sees the values when it is imported. Importing the package as a library
(the tests, another tool) reads no `.env` at all: set the variables yourself.

The locations themselves are the constants in paths.py (VAULT_PATH, ONEDRIVE_COURSEWORK, PIPELINE_CONFIG, ...), read
from the environment when paths.py is first imported. A settings object passed to each command was planned (R4) and
deferred on 2026-12-02: see docs/REFACTOR_PLAN.md.
"""
from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ENV_FILES = [REPO / ".env", REPO.parent / "my_ai_skills" / "my_ai_skills" / ".env"]
_loaded = False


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
    _loaded = True
    return found
