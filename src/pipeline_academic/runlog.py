"""The run log (docs/REFACTOR_PLAN.md, R5): diagnostics for you or a maintainer, kept apart from what a command
prints for you.

What a command prints is its user interface and stays a print. What goes here is what you need when something goes
wrong or is slow: every AI call (backend, inputs, time taken, reply size), each retry and why, each reply rejected as
malformed, and each failure a batch survives (diag.record).

    state/logs/pipeline.log     everything (DEBUG and up), 1 MB per file, the last 3 files kept
    stderr                      warnings and errors only; PIPELINE_LOG_LEVEL=info or debug shows more

setup() runs once, from a command's entry point (settings.start). Importing the package as a library (the tests,
another tool) sets nothing up, so nothing is written unless the caller configures logging itself.

The log never holds prompts, replies or file contents: only sizes, names and timings.
"""
from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler

ROOT = "pipeline_academic"
FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"
_done = False

logging.getLogger(ROOT).addHandler(logging.NullHandler())      # a library logs nothing unless asked


def get(name: str) -> logging.Logger:
    """The logger for a module: runlog.get(__name__)."""
    return logging.getLogger(name if name.startswith(ROOT) else f"{ROOT}.{name}")


def setup(level: str | None = None) -> logging.Logger:
    """The file log and the stderr warnings, once. -> the package's root logger."""
    global _done
    root = logging.getLogger(ROOT)
    if _done:
        return root
    from pipeline_academic.paths import LOG_DIR
    root.setLevel(logging.DEBUG)
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        fh = RotatingFileHandler(LOG_DIR / "pipeline.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(logging.Formatter(FORMAT, "%Y-%m-%d %H:%M:%S"))
        root.addHandler(fh)
    except OSError:                       # a read-only or missing state folder must not stop the command
        pass
    sh = logging.StreamHandler()
    sh.setLevel((level or os.environ.get("PIPELINE_LOG_LEVEL") or "warning").upper())
    sh.setFormatter(logging.Formatter("  %(levelname)s %(message)s"))
    root.addHandler(sh)
    root.propagate = False
    _done = True
    return root


def path():
    """Where the run log is written."""
    from pipeline_academic.paths import LOG_DIR
    return LOG_DIR / "pipeline.log"
