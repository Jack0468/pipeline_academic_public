"""Quiz checker with an academic-integrity gate before any AI call.

Usage:
    python -m pipeline_academic.quiz_check --unit ABCD1003 --quiz quiz_3
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime

from pipeline_academic import assignments, gemini, outcome
from pipeline_academic.ai.backend import with_retries
from pipeline_academic.common import PROMPTS, TZ, fill, find_sources, load_units, no_emoji, student, vault_unit_dir


def _yaml_scalar(value: str) -> str:
    """Quote a YAML scalar only when it contains characters that YAML treats specially."""
    return json.dumps(value) if any(c in value for c in (":", "#", "\n", '"')) else value


def _check_note(u: dict, quiz: dict, reply: str, when_iso: str, model: str) -> str:
    """Format the quiz check vault note with front matter."""
    ai_assisted = "true" if quiz["open"] else "false"
    front = [
        "---",
        f"unit: {u['code']}",
        "type: quiz check",
        f"quiz: {_yaml_scalar(quiz['name'])}",
        f"ai_assisted: {ai_assisted}",
        f"generated: {when_iso}",
        f"model: {model}",
        "share: never",
        "---",
        "",
    ]
    return "\n".join(front) + no_emoji(reply.strip()) + "\n"


def check_quiz(u: dict, quiz: dict, now: datetime) -> int:
    """Run the quiz checker after enforcing the open-quiz academic integrity gate."""
    if quiz["open"] and quiz["ai"] != "allowed":
        print(
            f"FAIL {u['code']} {quiz['slug']}: this quiz is still open and its rules don't allow AI "
            "(or haven't been checked): the checker runs after it closes, or on practice quizzes. "
            "Using AI where a quiz forbids it is academic misconduct.",
            flush=True,
        )
        return outcome.FAILED
    if not quiz["files"]:
        where = assignments.quiz_dir(u, quiz["slug"])
        print(f"FAIL {u['code']} {quiz['slug']}: no quiz files found; put screenshots or PDFs in {where}", flush=True)
        return outcome.FAILED
    template = (PROMPTS / "quiz_check.md").read_text("utf-8")
    prompt = fill(
        template,
        unit_code=u["code"],
        unit_name=u["name"],
        name=quiz["name"],
        closes=quiz["closes"].strftime("%Y-%m-%d %H:%M"),
        student=student(u),
    )
    quiz_pdfs, quiz_texts = assignments.split_inputs(quiz["files"], "QUIZ ATTEMPT")
    slides = find_sources(u, "lectures")
    try:
        reply = with_retries(gemini.generate, quiz_pdfs + slides, prompt, quiz_texts)
    except gemini.DailyQuotaExhausted as e:
        print(f"STOPPED: {e}", flush=True)
        return outcome.STOPPED
    except (RuntimeError, OSError) as e:
        return outcome.fail("quiz_check", f"{u['code']} {quiz['slug']}", e)
    out = vault_unit_dir(u) / "quizzes" / f"{quiz['slug']}_check.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(_check_note(u, quiz, reply, now.isoformat(timespec="seconds"), gemini.used_model()), "utf-8")
    print(f"  ok {out.name}: quiz check written (ai_assisted={str(quiz['open']).lower()})")
    return outcome.DONE


def main(argv: list[str] | None = None) -> int:
    """Check a quiz against the unit's lecture slides. Returns an outcome code."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Check quiz answers against lecture slides.")
    ap.add_argument("--unit", required=True, help="Unit code (e.g. ABCD1003)")
    ap.add_argument("--quiz", required=True, help="Quiz slug")
    args = ap.parse_args(argv)
    units = load_units([args.unit])
    if not units:
        print(f"FAIL {args.unit}: unit not found in config.", flush=True)
        return outcome.FAILED
    u = units[0]
    cur = datetime.now(TZ)
    quiz = assignments.find_quiz(u, args.quiz, now=cur)
    if quiz is None:
        print(f"FAIL {u['code']} {args.quiz}: quiz not found in unit config.", flush=True)
        return outcome.FAILED
    return check_quiz(u, quiz, cur)


if __name__ == "__main__":
    sys.exit(main())
