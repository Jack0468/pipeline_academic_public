"""Diagnostics for failures a run survives on purpose (docs/REFACTOR_PLAN.md, R5).

A batch step that must not stop the rest of a run (one Canvas course, one unit's outline, one handwriting chunk, one
lecture) catches the error, prints one line for you, and calls record(), which appends the full traceback to
state/logs/errors.log, so the cause can be found later without re-running anything.
"""
from __future__ import annotations

import traceback
from datetime import datetime


def record(where: str, exc: BaseException) -> None:
    """Append `exc` with its traceback to state/logs/errors.log, and a one-line note to the run log; never raises
    (diagnostics must not cause failures)."""
    try:
        from pipeline_academic import runlog
        # INFO, so it stays in the log file: the caller has already printed the one line the student needs
        runlog.get("diag").info("%s: %s: %s (traceback in errors.log)", where, type(exc).__name__, str(exc)[:300])
    except Exception:  # noqa: BLE001  (the log itself must never fail the run)
        pass
    try:
        from pipeline_academic.paths import LOG_DIR
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
        with open(LOG_DIR / "errors.log", "a", encoding="utf-8") as f:
            f.write(f"--- {datetime.now().isoformat(timespec='seconds')} {where}\n{tb}\n")
    except Exception:  # noqa: BLE001  (the log itself must never fail the run)
        pass
