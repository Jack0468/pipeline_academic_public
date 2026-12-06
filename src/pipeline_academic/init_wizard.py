"""Guided first setup: writes .env without opening an editor, then offers to add the first unit and install the
Obsidian panel (SETUP_REPORT.md, 2026-12-06: creating .env by hand blocked non-technical students on Windows).

    python scripts/pipeline.py init
    python scripts/pipeline.py init --vault ~/vault --coursework ~/uni --timezone Europe/London --ai handoff --yes
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import re
import shutil
import sys
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pipeline_academic import outcome, settings

AI_BACKENDS = ("handoff", "api", "command", "agy")
AI_HELP = (
    ("handoff", "free; paste each task into any chat AI (ChatGPT, Gemini, Claude, Copilot)"),
    ("api", "a Gemini API key from Google AI Studio (free tier: about 20 calls a day)"),
    ("command", "an agent CLI you already have (claude, codex or gemini)"),
    ("agy", "Google Antigravity CLI on a Google AI Pro subscription"),
)
AI_AGENTS = ("claude", "codex", "gemini")
DEFAULT_TIMEZONE = "Australia/Sydney"


def _clean_path(raw: str) -> Path | None:
    """Strip whitespace and matching surrounding quotes, then expand ~."""
    text = raw.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ('"', "'"):
        text = text[1:-1].strip()
    if not text:
        return None
    return Path(text).expanduser()


def _valid_timezone(name: str) -> bool:
    if not name or not name.strip():
        return False
    try:
        ZoneInfo(name.strip())
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        return False
    return True


def _format_env_value(value: str) -> str:
    """Quote values containing spaces, '#' or quotes so python-dotenv reads them back verbatim."""
    if any(ch in value for ch in (" ", "\t", "#", '"', "'")):
        escaped = value.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return value


def _read_existing_env(env_path: Path) -> dict[str, str]:
    """Read active values from env_path for prompt defaults without modifying os.environ."""
    if not env_path.exists():
        return {}
    from dotenv import dotenv_values
    return {k: v for k, v in dotenv_values(env_path).items() if v is not None}


def write_env(env_path: Path, updates: dict[str, str], example_path: Path | None = None) -> Path | None:
    """Write updates into env_path, backing up an existing file to .env.bak first; -> backup path or None."""
    backup: Path | None = None
    if env_path.exists():
        backup = env_path.with_name(env_path.name + ".bak")
        shutil.copyfile(env_path, backup)
        text = env_path.read_text("utf-8")
    else:
        if example_path is None:
            local = env_path.parent / ".env.example"
            example_path = local if local.exists() else settings.REPO / ".env.example"
        text = example_path.read_text("utf-8") if example_path.exists() else ""

    lines = text.splitlines()
    for name, value in updates.items():
        rendered = f"{name}={_format_env_value(value)}"
        active_re = re.compile(rf"^\s*(?:export\s+)?{re.escape(name)}\s*=")
        commented_re = re.compile(rf"^\s*#\s*(?:export\s+)?{re.escape(name)}\s*=")
        active_idx = next((i for i, ln in enumerate(lines) if active_re.match(ln)), None)
        if active_idx is not None:
            lines[active_idx] = rendered
            continue
        commented_idx = next((i for i, ln in enumerate(lines) if commented_re.match(ln)), None)
        if commented_idx is not None:
            lines[commented_idx] = rendered
            continue
        lines.append(rendered)

    env_path.parent.mkdir(parents=True, exist_ok=True)
    env_path.write_text("\n".join(lines) + ("\n" if lines else ""), "utf-8")
    return backup


def _ask_yes_no(prompt: str, default: bool, read) -> bool:
    hint = "Y/n" if default else "y/N"
    while True:
        ans = read(f"{prompt} [{hint}]: ").strip().lower()
        if not ans:
            return default
        if ans in ("y", "yes"):
            return True
        if ans in ("n", "no"):
            return False
        print("  Please answer y or n.")


def _resolve_vault(arg: str | None, existing: dict[str, str], non_interactive: bool, read) -> Path | None:
    if arg is not None:
        path = _clean_path(arg)
        if path is None or not path.is_dir():
            print(f"  FAIL vault folder does not exist: {path or arg}")
            return None
        if not (path / ".obsidian").is_dir():
            print(f"  WARN {path} has no .obsidian folder yet: open it in Obsidian once.")
        return path

    if non_interactive:
        default_raw = existing.get("VAULT_PATH", "").strip()
        path = _clean_path(default_raw) if default_raw else None
        if path is None or not path.is_dir():
            print("  FAIL --vault is required and must be an existing folder.")
            return None
        if not (path / ".obsidian").is_dir():
            print(f"  WARN {path} has no .obsidian folder yet: open it in Obsidian once.")
        return path

    default = existing.get("VAULT_PATH", "").strip()
    hint = f" [{default}]" if default else ""
    while True:
        raw = read(f"1. Obsidian vault folder{hint}: ")
        chosen = raw if raw.strip() else default
        path = _clean_path(chosen)
        if path is None:
            print("  FAIL please enter the path to your Obsidian vault folder.")
            continue
        if not path.is_dir():
            print(f"  FAIL folder not found: {path}. Create or open your vault in Obsidian first.")
            continue
        if not (path / ".obsidian").is_dir():
            print(f"  WARN {path} has no .obsidian folder yet: open it in Obsidian once.")
        return path


def _resolve_coursework(arg: str | None, existing: dict[str, str], non_interactive: bool, read) -> Path | None:
    if arg is not None:
        path = _clean_path(arg)
        if path is None:
            print("  FAIL coursework folder cannot be empty.")
            return None
        if path.exists() and not path.is_dir():
            print(f"  FAIL coursework path is a file, not a folder: {path}")
            return None
        if not path.exists():
            if non_interactive or _ask_yes_no(f"  Folder {path} does not exist yet. Create it?", True, read):
                try:
                    path.mkdir(parents=True, exist_ok=True)
                    print(f"  ok created {path}")
                except OSError as exc:
                    print(f"  FAIL could not create {path}: {exc}")
                    return None
            else:
                print(f"  FAIL coursework folder does not exist: {path}")
                return None
        return path

    if non_interactive:
        default_raw = existing.get("ONEDRIVE_COURSEWORK", "").strip()
        path = _clean_path(default_raw) if default_raw else None
        if path is None:
            print("  FAIL --coursework is required.")
            return None
        if path.exists() and not path.is_dir():
            print(f"  FAIL coursework path is a file, not a folder: {path}")
            return None
        if not path.exists():
            try:
                path.mkdir(parents=True, exist_ok=True)
                print(f"  ok created {path}")
            except OSError as exc:
                print(f"  FAIL could not create {path}: {exc}")
                return None
        return path

    default = existing.get("ONEDRIVE_COURSEWORK", "").strip()
    hint = f" [{default}]" if default else ""
    while True:
        raw = read(f"2. Coursework folder (one subfolder per unit){hint}: ")
        chosen = raw if raw.strip() else default
        path = _clean_path(chosen)
        if path is None:
            print("  FAIL please enter the path to your coursework folder.")
            continue
        if path.exists() and not path.is_dir():
            print(f"  FAIL {path} is a file, not a folder.")
            continue
        if not path.exists():
            if _ask_yes_no(f"  {path} does not exist yet. Create it?", True, read):
                try:
                    path.mkdir(parents=True, exist_ok=True)
                    print(f"  ok created {path}")
                except OSError as exc:
                    print(f"  FAIL could not create {path}: {exc}")
                    continue
            else:
                continue
        return path


def _resolve_timezone(arg: str | None, existing: dict[str, str], non_interactive: bool, read) -> str | None:
    default = existing.get("PIPELINE_TIMEZONE") or os.environ.get("PIPELINE_TIMEZONE") or DEFAULT_TIMEZONE
    if arg is not None:
        tz = arg.strip()
        if not _valid_timezone(tz):
            print(f"  FAIL {tz!r} is not valid: use an IANA name like Europe/London or America/New_York.")
            return None
        return tz

    if non_interactive:
        if not _valid_timezone(default):
            print(f"  FAIL {default!r} is not valid: use an IANA name like Europe/London or America/New_York.")
            return None
        return default

    while True:
        raw = read(f"3. Time zone [{default}]: ").strip()
        tz = raw or default
        if _valid_timezone(tz):
            return tz
        print(f"  FAIL {tz!r} is not recognised: enter an IANA name like Europe/London or America/New_York.")


def _resolve_ai(
    ai_arg: str | None,
    agent_arg: str | None,
    existing: dict[str, str],
    non_interactive: bool,
    read,
    secret,
) -> dict[str, str] | None:
    default_ai = existing.get("GEMINI_BACKEND", "").strip().lower()
    if default_ai not in AI_BACKENDS:
        default_ai = "handoff"

    if ai_arg is not None:
        ai = ai_arg.strip().lower()
        if ai not in AI_BACKENDS:
            print(f"  FAIL unknown AI backend {ai_arg!r}: choose one of {', '.join(AI_BACKENDS)}.")
            return None
    elif non_interactive:
        ai = default_ai
    else:
        print("4. Choose your AI:")
        for name, desc in AI_HELP:
            print(f"  {name:<8} {desc}")
        while True:
            raw = read(f"AI backend ({', '.join(AI_BACKENDS)}) [{default_ai}]: ").strip().lower()
            ai = raw or default_ai
            if ai in AI_BACKENDS:
                break
            print(f"  FAIL choose one of: {', '.join(AI_BACKENDS)}.")

    result = {"GEMINI_BACKEND": ai}

    if ai == "api":
        if non_interactive:
            key = os.environ.get("GEMINI_API_KEY", "").strip()
            if key:
                result["GEMINI_API_KEY"] = key
            elif not existing.get("GEMINI_API_KEY"):
                print("  WARN GEMINI_API_KEY is not set in the environment: add it before running AI commands.")
        else:
            key = secret("  Gemini API key (input hidden; Enter to skip for now): ").strip()
            if key:
                result["GEMINI_API_KEY"] = key
            elif not existing.get("GEMINI_API_KEY"):
                print("  WARN no Gemini API key entered: add GEMINI_API_KEY to .env before running AI commands.")

    if ai == "command":
        default_agent = existing.get("AI_AGENT", "").strip().lower()
        if default_agent not in AI_AGENTS:
            default_agent = "claude"
        if agent_arg is not None:
            agent = agent_arg.strip().lower()
            if agent not in AI_AGENTS:
                print(f"  FAIL unknown agent {agent_arg!r}: choose one of {', '.join(AI_AGENTS)}.")
                return None
        elif non_interactive:
            agent = default_agent
        else:
            while True:
                raw = read(f"  Which agent CLI ({', '.join(AI_AGENTS)}) [{default_agent}]: ").strip().lower()
                agent = raw or default_agent
                if agent in AI_AGENTS:
                    break
                print(f"  FAIL choose one of: {', '.join(AI_AGENTS)}.")
        result["AI_AGENT"] = agent
    elif agent_arg is not None:
        agent = agent_arg.strip().lower()
        if agent not in AI_AGENTS:
            print(f"  FAIL unknown agent {agent_arg!r}: choose one of {', '.join(AI_AGENTS)}.")
            return None
        result["AI_AGENT"] = agent

    return result


def _resolve_optional(
    outline_arg: str | None,
    canvas_arg: str | None,
    existing: dict[str, str],
    non_interactive: bool,
    read,
) -> dict[str, str]:
    result: dict[str, str] = {}

    if outline_arg is not None:
        if outline_arg.strip():
            result["UNIT_OUTLINE_URL"] = outline_arg.strip()
    elif not non_interactive:
        cur = existing.get("UNIT_OUTLINE_URL", "").strip()
        hint = f" [{cur}]" if cur else " [Enter to skip]"
        raw = read(f"5a. Unit outline URL pattern, optional{hint}: ").strip()
        if raw:
            result["UNIT_OUTLINE_URL"] = raw

    if canvas_arg is not None:
        if canvas_arg.strip():
            result["CANVAS_BASE"] = canvas_arg.strip()
    elif not non_interactive:
        cur = existing.get("CANVAS_BASE", "").strip()
        hint = f" [{cur}]" if cur else " [Enter to skip]"
        raw = read(f"5b. Canvas address, optional (e.g. https://canvas.example.edu){hint}: ").strip()
        if raw:
            result["CANVAS_BASE"] = raw

    return result


def _sync_loaded_paths(vault: Path, coursework: Path, timezone: str, outline_url: str | None) -> None:
    """Keep already-imported paths.py constants aligned with newly written default .env settings."""
    paths = sys.modules.get("pipeline_academic.paths")
    if paths is None:
        return
    paths.VAULT = vault
    paths.ONEDRIVE_COURSEWORK = coursework
    paths.TIMEZONE = timezone
    if outline_url is not None:
        paths.UNIT_OUTLINE_URL = outline_url
    if not os.environ.get("PIPELINE_PRIVATE"):
        paths.PRIVATE_DIR = vault / "_pipeline"
        paths.COURSE_INVENTORY = paths.PRIVATE_DIR / "course_inventory.md"


def _ai_needs(ai: str) -> str:
    """What the chosen AI still needs on this computer, in one sentence ("" when it's ready)."""
    import importlib.util

    def missing(mod: str) -> bool:      # a dotted name raises when its parent package isn't installed at all
        try:
            return importlib.util.find_spec(mod) is None
        except ModuleNotFoundError:
            return True
    if ai == "api" and missing("google.genai"):
        py = Path(sys.executable).as_posix()
        return (f'The Gemini API needs its package: uv pip install --python "{py}" -e ".[ai]" '
                '(or: python -m pip install -e ".[ai]").')
    if ai == "agy" and not (shutil.which("agy") or shutil.which("agy.exe")):
        return "The agy backend needs Google's Antigravity CLI installed and logged in: see docs/GEMINI_SETUP.md."
    return ""


def _run_doctor() -> None:
    from pipeline_academic import pipeline
    checks = pipeline.doctor()
    problems = [c for c in checks if c.get("status") != "ok"]
    if problems:
        print("\nDoctor check (items still to finish):")
        for c in problems:
            tag = str(c.get("status", "warn")).upper()
            fix = c.get("fix") or ""
            print(f"  {tag:<4} {c['check']}" + (f": {fix}" if fix else ""))
    else:
        print("  ok doctor checks passed.")


def _print_next_steps() -> None:
    print("\nNext steps:")
    print("  1. Open your vault in Obsidian (turn on Study loop under Settings -> Community plugins).")
    print("  2. Click the graduation cap in the left ribbon to open the Study loop panel.")
    print("  3. Press Update my plan to build your vault pages and study schedule.")


def main(argv: list[str] | None = None, read=input, secret=getpass.getpass) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser(prog="pipeline init", description=__doc__.split("\n\n")[0])
    ap.add_argument("--vault", help="your Obsidian vault folder (must exist)")
    ap.add_argument("--coursework", help="your coursework folder (one subfolder per unit)")
    ap.add_argument("--timezone", help="IANA time zone name, e.g. Europe/London or America/New_York")
    ap.add_argument("--ai", help="AI backend: handoff, api, command or agy")
    ap.add_argument("--agent", help="with --ai command: claude, codex or gemini")
    ap.add_argument("--outline-url", help="optional unit outline URL pattern")
    ap.add_argument("--canvas", help="optional Canvas address, e.g. https://canvas.example.edu")
    ap.add_argument("--yes", action="store_true", help="accept defaults without asking; write .env and run doctor")
    ap.add_argument("--env", type=Path, help="where to write .env (default: .env in the repository folder)")
    a = ap.parse_args(argv)

    env_path = a.env.expanduser() if a.env is not None else settings.ENV_FILES[0]
    is_default_env = env_path.resolve() == settings.ENV_FILES[0].resolve()
    existing = _read_existing_env(env_path)
    non_interactive = a.yes

    if not non_interactive:
        print("pipeline_academic setup: answer each question, or press Enter for the default in [brackets].")

    try:
        vault = _resolve_vault(a.vault, existing, non_interactive, read)
        if vault is None:
            return outcome.FAILED
        coursework = _resolve_coursework(a.coursework, existing, non_interactive, read)
        if coursework is None:
            return outcome.FAILED
        timezone = _resolve_timezone(a.timezone, existing, non_interactive, read)
        if timezone is None:
            return outcome.FAILED
        ai_settings = _resolve_ai(a.ai, a.agent, existing, non_interactive, read, secret)
        if ai_settings is None:
            return outcome.FAILED
        optional_settings = _resolve_optional(a.outline_url, a.canvas, existing, non_interactive, read)
    except (KeyboardInterrupt, EOFError):
        print("\n  FAIL setup cancelled.")
        return outcome.FAILED

    updates: dict[str, str] = {
        "VAULT_PATH": vault.as_posix(),
        "ONEDRIVE_COURSEWORK": coursework.as_posix(),
        "PIPELINE_TIMEZONE": timezone,
        **ai_settings,
        **optional_settings,
    }

    try:
        backup = write_env(env_path, updates)
    except OSError as exc:
        print(f"  FAIL could not write {env_path}: {exc}")
        return outcome.FAILED

    if backup is not None:
        print(f"  ok backed up existing {env_path.name} to {backup.name}")
    print(f"  ok wrote {env_path.name}: {', '.join(updates)}")
    needs = _ai_needs(updates["GEMINI_BACKEND"])
    if needs:
        print(f"  WARN {needs}")
    import importlib.util
    if (updates.get("UNIT_OUTLINE_URL") or updates.get("CANVAS_BASE")) and importlib.util.find_spec("bs4") is None:
        print('  WARN Canvas and unit outlines need their package: uv pip install --python '
              f'"{Path(sys.executable).as_posix()}" -e ".[canvas]".')

    saved_env = {k: os.environ.get(k) for k in updates}
    try:
        for k, v in updates.items():
            os.environ[k] = v
        if is_default_env:
            _sync_loaded_paths(vault, coursework, timezone, updates.get("UNIT_OUTLINE_URL"))

        if not non_interactive:
            try:
                if _ask_yes_no("Add your first unit now?", True, read):
                    from pipeline_academic import add_unit
                    try:
                        rc = add_unit.main([], read=read)
                        if rc != outcome.DONE:
                            print("  WARN unit not added (run 'python scripts/pipeline.py add-unit' later).")
                    except SystemExit as exc:
                        print(f"  WARN unit not added ({exc}); run 'python scripts/pipeline.py add-unit' later.")

                if _ask_yes_no("Install the Obsidian Study loop panel into your vault now?", True, read):
                    from pipeline_academic import install_plugin
                    os.environ["VAULT_PATH"] = str(vault)
                    try:
                        dest = install_plugin.install(vault)
                        if dest and (dest / "manifest.json").exists():
                            version = json.loads((dest / "manifest.json").read_text("utf-8")).get("version", "")
                            print(f"  ok installed Study loop {version} in {dest}")
                        else:
                            print(f"  ok installed Study loop in {vault}")
                    except SystemExit as exc:
                        print(f"  WARN plugin not installed: {exc}")
            except (KeyboardInterrupt, EOFError):
                print("\n  WARN skipped remaining interactive steps.")

        _run_doctor()
        _print_next_steps()
    finally:
        if not is_default_env:
            for k, old in saved_env.items():
                if old is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = old

    return outcome.DONE


if __name__ == "__main__":
    sys.exit(main())
