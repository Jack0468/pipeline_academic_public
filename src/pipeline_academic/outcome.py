"""How a command ended, as its exit code, so pipeline.py --json and the Obsidian panel can tell the student the truth.

    DONE     0   everything that could be done was done
    FAILED   1   something failed (each failure printed as one FAIL line, its traceback in state/logs/errors.log)
    STOPPED  2   stopped on purpose and resumable: the AI's daily quota ran out, or a hand-off is waiting for its reply

A command's main() returns one of these and its __main__ block passes it to sys.exit.
"""
from __future__ import annotations

DONE, FAILED, STOPPED = 0, 1, 2
NAMES = {DONE: "done", FAILED: "failed", STOPPED: "stopped"}


def name(code: int) -> str:
    """'done', 'stopped' or 'failed' (any other non-zero exit, such as a crash, is a failure)."""
    return NAMES.get(code, "failed")


def worst(codes) -> int:
    """The outcome of several steps: failed beats stopped beats done."""
    codes = [c if c in NAMES else FAILED for c in codes]
    return FAILED if FAILED in codes else STOPPED if STOPPED in codes else DONE


def fail(where: str, what: str, exc: BaseException) -> int:
    """One FAIL line for the student, the traceback to errors.log; -> FAILED."""
    from pipeline_academic import diag
    print(f"  FAIL {what}: {str(exc)[:300]}", flush=True)
    diag.record(where, exc)
    return FAILED
