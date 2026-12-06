"""Two-gear assignment help: gear 1 (hints + error log) and gear 2 (finishing draft + AI declaration).

Usage:
    python -m pipeline_academic.assignment_help --unit ABCD1003 --assignment lab_report_2
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

from pipeline_academic import assignments, gemini, outcome
from pipeline_academic.ai.backend import with_retries
from pipeline_academic.common import PROMPTS, TZ, fill, find_sources, load_units, no_emoji, student, vault_unit_dir
from pipeline_academic.scaffold_vault import ensure_error_log
from pipeline_academic.vault import ledger

_FENCE = re.compile(r"```(?:json)?\s*\n(.*?)```", re.S | re.I)
_DECL_HEADING = re.compile(r"(?im)^#{1,3}\s+ai[- ]use declaration\b.*$|^#{1,3}\s+ai declaration\b.*$")


def _yaml_scalar(value: str) -> str:
    """Quote a YAML scalar only when it contains characters that YAML treats specially."""
    return json.dumps(value) if any(c in value for c in (":", "#", "\n", '"')) else value


def extract_parts(reply: str) -> tuple[str, list[dict]]:
    """Split the trailing fenced JSON parts block from a hints reply -> (markdown body, parts)."""
    for m in reversed(list(_FENCE.finditer(reply))):
        try:
            data = json.loads(m.group(1).strip())
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict) and isinstance(data.get("parts"), list):
            body = (reply[: m.start()] + reply[m.end() :]).strip()
            return body, [p for p in data["parts"] if isinstance(p, dict)]
    return reply.strip(), []


def append_error_log(u: dict, a: dict, parts: list[dict], when: str) -> int:
    """Append each assignment part marked wrong to the unit's error log once."""
    log = ensure_error_log(u)
    entries = []
    for p in parts:
        if str(p.get("status", "")).strip().lower() != "wrong":
            continue
        part = str(p.get("part") or "").strip()
        if not part:
            continue
        marker = f"<!-- assignment:{a['slug']}:{part} -->"
        hint = no_emoji(str(p.get("hint") or "").strip())
        entries.append((marker, f"- {when} · **{a['name']} {part}**: {hint} {marker}"))
    if not entries:
        return 0
    text, n = ledger.append_once(
        log.read_text("utf-8"),
        entries,
        "## From assignment hints (appended by assignment_help.py)",
        heading_found="## From assignment hints",
    )
    if text is not None:
        log.write_text(text, "utf-8")
    return n


def _collect_inputs(u: dict, a: dict) -> tuple[list[Path], list[str]]:
    """Gather brief files, student working files, and lecture slides into (attachments, text blocks)."""
    brief_pdfs, brief_texts = assignments.split_inputs(a["brief"], "ASSIGNMENT BRIEF")
    work_pdfs, work_texts = assignments.split_inputs(a["working"], "STUDENT WORKING")
    slides = find_sources(u, "lectures")
    return brief_pdfs + work_pdfs + slides, brief_texts + work_texts


def _hints_note(u: dict, a: dict, body: str, when_iso: str, model: str) -> str:
    """Format the gear 1 hints note with front matter."""
    front = [
        "---",
        f"unit: {u['code']}",
        "type: assignment hints",
        f"assignment: {_yaml_scalar(a['name'])}",
        "gear: 1",
        f"generated: {when_iso}",
        f"model: {model}",
        "share: never",
        "---",
        "",
        "> [!info] Gear 1 hints only (never a full solution). Work each part yourself and re-check.",
        "",
    ]
    return "\n".join(front) + no_emoji(body) + "\n"


def _draft_note(u: dict, a: dict, body: str, when_iso: str, model: str) -> str:
    """Format the gear 2 finishing draft note with front matter."""
    front = [
        "---",
        f"unit: {u['code']}",
        "type: assignment draft",
        f"assignment: {_yaml_scalar(a['name'])}",
        "gear: 2",
        f"generated: {when_iso}",
        f"model: {model}",
        "share: never",
        "---",
        "",
        "> [!check] Gear 2 finishing draft. Verify every marked number and citation yourself before submitting.",
        "",
    ]
    return "\n".join(front) + no_emoji(body) + "\n"


def _declaration_note(u: dict, a: dict, when_iso: str, model: str, ai_summary: str) -> str:
    """Format the gear 2 AI-use declaration note."""
    since = a["gear2_since"] or when_iso
    lines = [
        "---",
        f"unit: {u['code']}",
        "type: ai declaration",
        f"assignment: {_yaml_scalar(a['name'])}",
        "gear: 2",
        f"gear2_since: {since}",
        f"generated: {when_iso}",
        f"model: {model}",
        "share: never",
        "---",
        "",
        f"# {u['code']} {a['name']} - AI-use declaration",
        "",
        f"- **Gear 2 began:** {since}",
        f"- **Model used:** {model}",
        "- **What the AI did:** drafted from the student's working files, checked calculations against course "
        "material, and marked numerical values for the student to verify.",
        "- **Student ownership:** you must review every section, verify every number and reference yourself, "
        "and own the final submitted work.",
    ]
    if ai_summary:
        lines += ["", "## Model declaration notes", "", no_emoji(ai_summary)]
    return "\n".join(lines) + "\n"


def _split_draft_and_declaration(reply: str) -> tuple[str, str]:
    """Separate an optional AI-use declaration section from the end of a gear 2 draft reply."""
    m = _DECL_HEADING.search(reply)
    if not m:
        return reply.strip(), ""
    return reply[: m.start()].strip(), reply[m.end() :].strip()


def _fill_prompt(filename: str, u: dict, a: dict, when_iso: str) -> str:
    """Load a prompt template from PROMPTS and fill assignment placeholders."""
    template = (PROMPTS / filename).read_text("utf-8")
    return fill(
        template,
        unit_code=u["code"],
        unit_name=u["name"],
        name=a["name"],
        due=a["due"].strftime("%Y-%m-%d %H:%M"),
        student=student(u),
        gear2_since=a["gear2_since"] or when_iso,
    )


def run_gear1(u: dict, a: dict, now: datetime) -> int:
    """Run gear 1 (hints only): check working, call AI, write hints note, append wrong parts to error log. Only where
    the assignment's rules allow AI: hints on assessed work are still AI use."""
    if a["ai"] != "allowed":
        reason = ("its rules don't allow AI" if a["ai"] == "not allowed" else
                  "its AI rules haven't been checked (set `ai: allowed` in the unit config if its instructions "
                  "allow AI)")
        print(f"FAIL {u['code']} {a['slug']}: assignment help is off because {reason}. Study the course content "
              "instead (Prepare new lectures, Practise my gaps); using AI where an assessment forbids it is academic "
              "misconduct.", flush=True)
        return outcome.FAILED
    if not a["working"]:
        where = assignments.working_dir(u, a["slug"])
        print(f"FAIL {u['code']} {a['slug']}: no working files found; put your working in {where}", flush=True)
        return outcome.FAILED
    when_iso = now.isoformat(timespec="seconds")
    prompt = _fill_prompt("assignment_hints.md", u, a, when_iso)
    pdfs, texts = _collect_inputs(u, a)
    try:
        reply = with_retries(gemini.generate, pdfs, prompt, texts)
    except gemini.DailyQuotaExhausted as e:
        print(f"STOPPED: {e}", flush=True)
        return outcome.STOPPED
    except (RuntimeError, OSError) as e:
        return outcome.fail("assignment_help", f"{u['code']} {a['slug']}", e)
    body, parts = extract_parts(reply)
    out = vault_unit_dir(u) / "assignments" / f"{a['slug']}_hints.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(_hints_note(u, a, body, when_iso, gemini.used_model()), "utf-8")
    n_log = append_error_log(u, a, parts, now.strftime("%Y-%m-%d"))
    print(f"  ok {out.name}: gear 1 hints written; {n_log} item(s) added to error_log")
    return outcome.DONE


def run_gear2(u: dict, a: dict, now: datetime) -> int:
    """Run gear 2 (finishing): re-verify gear == 2 and ai == 'allowed', then write draft and declaration."""
    if a["gear"] != 2:
        print(
            f"FAIL {u['code']} {a['slug']}: gear 2 is not active (currently in gear {a['gear']}); "
            f"switch with assignments.py --unit {u['code']} --assignment {a['slug']} --gear 2",
            flush=True,
        )
        return outcome.FAILED
    if a["ai"] != "allowed":
        reason = (
            "its rules don't allow AI"
            if a["ai"] == "not allowed"
            else "its AI rules are unknown (set `ai: allowed` in the unit config if they allow AI)"
        )
        print(f"FAIL {u['code']} {a['slug']}: gear 2 refused because {reason}.", flush=True)
        return outcome.FAILED
    when_iso = now.isoformat(timespec="seconds")
    prompt = _fill_prompt("assignment_draft.md", u, a, when_iso)
    pdfs, texts = _collect_inputs(u, a)
    try:
        reply = with_retries(gemini.generate, pdfs, prompt, texts)
    except gemini.DailyQuotaExhausted as e:
        print(f"STOPPED: {e}", flush=True)
        return outcome.STOPPED
    except (RuntimeError, OSError) as e:
        return outcome.fail("assignment_help", f"{u['code']} {a['slug']}", e)
    draft_body, ai_summary = _split_draft_and_declaration(reply)
    model = gemini.used_model()
    folder = vault_unit_dir(u) / "assignments"
    folder.mkdir(parents=True, exist_ok=True)
    draft = folder / f"{a['slug']}_draft.md"
    decl = folder / f"{a['slug']}_ai_declaration.md"
    draft.write_text(_draft_note(u, a, draft_body, when_iso, model), "utf-8")
    decl.write_text(_declaration_note(u, a, when_iso, model, ai_summary), "utf-8")
    print(f"  ok {draft.name} and {decl.name}: gear 2 finishing draft and AI declaration written")
    return outcome.DONE


def main(argv: list[str] | None = None) -> int:
    """Run assignment help in the assignment's current gear (or an explicitly requested gear). Returns outcome."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Run assignment help (gear 1 hints or gear 2 finishing).")
    ap.add_argument("--unit", required=True, help="Unit code (e.g. ABCD1003)")
    ap.add_argument("--assignment", required=True, help="Assignment slug")
    ap.add_argument(
        "--gear", type=int, choices=(1, 2), help="Optional gear to run (gear 2 still requires state gear 2)"
    )
    args = ap.parse_args(argv)
    units = load_units([args.unit])
    if not units:
        print(f"FAIL {args.unit}: unit not found in config.", flush=True)
        return outcome.FAILED
    u = units[0]
    cur = datetime.now(TZ)
    a = assignments.find_assignment(u, args.assignment, now=cur)
    if a is None:
        print(f"FAIL {u['code']} {args.assignment}: assignment not found in unit config.", flush=True)
        return outcome.FAILED
    gear = args.gear if args.gear is not None else a["gear"]
    return run_gear2(u, a, cur) if gear == 2 else run_gear1(u, a, cur)


if __name__ == "__main__":
    sys.exit(main())
