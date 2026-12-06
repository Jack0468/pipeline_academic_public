"""python -m pipeline_academic <command> [arguments]: every command in one place (docs/REFACTOR_PLAN.md, R1 and R4).

The front-end commands (doctor, status, refresh, mark, practice) are pipeline.py's; every other command is a module
of this package run as a script, with its own --help.
"""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

FRONT = {"doctor", "status", "refresh", "refresh-marks", "mark", "practice", "nightly", "tool", "add-unit",
         "settings", "assignment", "gear", "quiz", "init"}


def commands() -> list[str]:
    """Modules that run as a command (they have a __main__ block)."""
    here = Path(__file__).parent
    return sorted(p.stem for p in here.glob("*.py")
                  if not p.stem.startswith("_") and 'if __name__ == "__main__":' in p.read_text("utf-8"))


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    from pipeline_academic import settings
    settings.start()                        # .env and the run log, once, before any module reads a location
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip() + "\n\nCommands:\n  " + "  ".join(sorted(FRONT)) + "\n  " + "\n  ".join(commands()))
        return 0
    if argv[0] in FRONT:
        from pipeline_academic import pipeline
        return pipeline.main(argv)
    if argv[0] not in commands():
        print(f"unknown command {argv[0]!r}: python -m pipeline_academic --help lists them", file=sys.stderr)
        return 2
    sys.argv = [f"{argv[0]}.py", *argv[1:]]
    runpy.run_module(f"pipeline_academic.{argv[0]}", run_name="__main__", alter_sys=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
