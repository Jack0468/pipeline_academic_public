"""Check your handwritten recall attempts (blurts) against the slides and the recall file.

You answer a lecture's free-recall prompts from memory on paper, numbered like the prompts, and save the
scan as `<unit OneDrive folder>/summary_recall/recall_L<n>.pdf`. Extra attempts are fine:
recall_L1_2.pdf, recall_L1_2026-11-20.pdf. The glob is `sources.recall_attempts` in the unit config.
For each new or changed attempt, one AI call (attempt PDF + that lecture's slides + its recall file):

  - <vault>/units/<id>/recall_checks/<stem>.md   verdict per prompt (correct partial wrong not attempted) with
    what you wrote, the check against the slides (page refs), the fix, misconceptions, and tonight's re-test list
  - practice/error_log.md                         wrong and partial items appended once each
  - 00_dashboard/progress.md                      the lecture is ticked if score ≥ `recall_pass` (0.6)
  - 00_dashboard/recall_checks.md                 every check, with scores (regenerated)

score = (correct + ½ partial) / total prompts

Usage:
    python scripts/grade_recall.py [--unit ABCD1001] [--force] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

from pipeline_academic import gemini, outcome, pdf_tools, progress
from pipeline_academic.ai import tasks
from pipeline_academic.ai.backend import retrying
from pipeline_academic.common import (
    ALLOW_SAT_HELP,
    CONFIG,
    PROMPTS,
    TZ,
    VAULT,
    Manifest,
    file_hash,
    file_uri,
    fill,
    find_sources,
    lecture_labels,
    load_units,
    load_yaml,
    md_section,
    unit_path,
    work_units,
)
from pipeline_academic.vault import ledger
from pipeline_academic.vault import progress as progress_md
from pipeline_academic.vault.markdown import front_matter

DEFAULT_GLOB = "summary_recall/recall_*.pdf"


def attempt_label(p: Path, labels: set[str]) -> str | None:
    """recall_L1.pdf → L1; recall_L6a_2.pdf → L6a; picks the longest matching lecture label."""
    m = re.match(r"recall_(.+)$", p.stem, re.I)
    if not m:
        return None
    rest = m.group(1)
    hits = [lab for lab in labels if re.match(rf"{re.escape(lab)}(?![0-9a-z])", rest, re.I)]
    return max(hits, key=len) if hits else None


def parse_result(text: str) -> tuple[str, dict]:
    """(Markdown, summary) of a check reply, ({} when the summary is missing or unreadable). Unvalidated: the
    checks themselves go through ai.tasks, which validates and asks again."""
    md, raw = tasks.split_summary(text)
    if raw is None:
        return text, {}
    try:
        return md, json.loads(raw)
    except ValueError:
        return text, {}


def score(d: dict) -> float | None:
    """(correct + ½ partial) / prompts not deferred to the notes sheet (open-book strategy isn't a miss)."""
    t = (d.get("total") or 0) - d.get("deferred", 0)
    return (d.get("correct", 0) + 0.5 * d.get("partial", 0)) / t if t > 0 else None


def append_notes_sheet(u, stem: str, label: str, d: dict) -> int:
    """Deferred items → a to-do list on the unit's notes sheet (append-only, once each)."""
    sheet = unit_path(u, "notes_sheet")
    if not sheet.exists():
        return 0
    entries = [(f"recall:{stem}:{it.get('n')}",
                f"- [ ] **{label} Q{it.get('n')}**: {it.get('fix', '').strip()} <!-- recall:{stem}:{it.get('n')} -->")
               for it in d.get("items", []) if it.get("verdict") == "deferred"]
    text, n = ledger.append_once(sheet.read_text("utf-8"), entries, "## To add (from recall checks)",
                                 replace=f"<!-- recall:{stem}:", keep_ticked=True)   # a re-check replaces, ticks stay
    if text:
        sheet.write_text(text, "utf-8")
    return n


def append_errors(u, stem: str, label: str, d: dict, when: str) -> int:
    from pipeline_academic.scaffold_vault import ensure_error_log
    log = ensure_error_log(u)
    entries = [(f"recall:{stem}:{it.get('n')}",
                f"- {when} · **{label} recall Q{it.get('n')}** ({it.get('verdict')}): {it.get('fix', '').strip()} "
                f"<!-- recall:{stem}:{it.get('n')} -->")
               for it in d.get("items", []) if it.get("verdict") in ("wrong", "partial")]
    # re-checking an attempt replaces its earlier generated lines (they may hold superseded verdicts)
    text, n = ledger.append_once(log.read_text("utf-8"), entries, "## From recall checks (appended by grade_recall.py)",
                                 heading_found="## From recall checks", replace=f"<!-- recall:{stem}:")
    if text:
        log.write_text(text, "utf-8")
    return n


def tick(u, label: str) -> bool:
    if not progress.PAGE.exists():
        return False
    new = progress_md.tick(progress.PAGE.read_text("utf-8"), u["code"], label)
    if new is None:
        return False
    progress.PAGE.write_text(new, "utf-8")
    return True


def dashboard() -> None:
    rows = []
    for u in load_units():
        for p in sorted(unit_path(u, "recall_checks").glob("*.md")):
            fm = front_matter(p.read_text("utf-8"))
            rows.append((u["code"], fm.get("lecture", "?"), fm.get("attempt_date", ""), fm.get("score", ""),
                         fm.get("tally", ""), f"[[units/{u['id']}/recall_checks/{p.stem}|{p.stem}]]"))
    L = [
        "---",
        "source: generated",
        "generator: pipeline_academic/scripts/grade_recall.py",
        "---",
        "",
        "# Recall checks",
        "",
        "> [!tip] Scan a from-memory attempt to `summary_recall/recall_L<n>.pdf` in the unit's "
        "OneDrive folder, then run `scripts\\nightly_ai.ps1` (or `grade_recall.py`). Redo each check's "
        "*Re-test tonight* items in the evening review.",
        "",
        "| Unit | Lecture | Attempt | Score | correct/partial/wrong/not attempted/deferred | Check |",
        "|---|---|---|---|---|---|",
    ]
    L += [f"| {a} | {b} | {c} | {d} | {e} | {f} |" for a, b, c, d, e, f in rows] or ["| – | – | – | – | – | – |"]
    (VAULT / "00_dashboard").mkdir(parents=True, exist_ok=True)      # a check can run before the first refresh
    (VAULT / "00_dashboard" / "recall_checks.md").write_text("\n".join(L) + "\n", "utf-8")


def ask(u: dict, label: str, att: Path, slides_pdf: Path, recall_file: Path, template: str) -> tuple[str, dict, str]:
    """(check Markdown, validated summary or {}, why it is unusable or ''). The slides sent are only the pages the
    prompts cite. Raises DailyQuotaExhausted."""
    prompt = fill(template, unit_code=u["code"], unit_name=u["name"], label=label)
    texts = [f"RECALL FILE for {label}:\n\n{recall_file.read_text('utf-8')}"] if recall_file.exists() else []
    try:
        cited = pdf_tools.referenced_pages(md_section(recall_file.read_text("utf-8"), "Free-recall prompts")) \
            if recall_file.exists() else set()
        slides = pdf_tools.slide_subset(slides_pdf, cited)    # only the pages the prompts cite
        if slides != slides_pdf:
            texts.append(f"NOTE: the slides attached are only the pages the prompts cite (with a page either "
                         f"side), in order: original pages {sorted(cited)}. Cite ORIGINAL page numbers as the "
                         "recall file does.")
        md, data = tasks.run(tasks.RECALL_CHECK, retrying(gemini.generate), [att, slides], prompt, texts=texts,
                             temperature=0.1)
        return md, data, ""
    except tasks.MalformedReply as e:       # asked twice: keep the text, file nothing
        return tasks.split_summary(e.reply)[0], {}, "; ".join(e.problems[:3])


def tally_of(data: dict) -> str:
    return (f"{data.get('correct', 0)}/{data.get('partial', 0)}/{data.get('wrong', 0)}/{data.get('missing', 0)}"
            f"/{data.get('deferred', 0)}" if data else "")


def check_note(u: dict, label: str, att: Path, slides_pdf: Path, md: str, data: dict, when: str) -> str:
    sc = score(data)
    front = ["---", f"unit: {u['code']}", "type: recall check", f"lecture: {label}", "source: recall-check",
             f"attempt_date: {when}", f"score: {'' if sc is None else f'{sc:.0%}'}", f"tally: {tally_of(data)}",
             f"model: {gemini.used_model()}", f"attempt: \"{file_uri(att)}\"",
             f"slides: \"{file_uri(slides_pdf)}\"", "---", "",
             f"> [!check] AI check of your handwriting against the slides. If a verdict looks wrong, "
             f"the slide page is the authority. [Your attempt]({file_uri(att)}) · "
             f"[[units/{u['id']}/recall/{u['code']}_{label}|recall prompts]]", "", ""]
    return "\n".join(front) + md + "\n"


def file_result(u: dict, att: Path, label: str, data: dict, out: Path, when: str, passmark: float) -> None:
    """The error-log and notes-sheet lines, the progress tick at the pass mark, and the summary line."""
    sc = score(data)
    n_err = append_errors(u, att.stem, label, data, when)
    n_sheet = append_notes_sheet(u, att.stem, label, data)
    ticked = sc is not None and sc >= passmark and tick(u, label)
    print(f"    ok {out.name}: score {'?' if sc is None else f'{sc:.0%}'} ({tally_of(data)} correct/partial/wrong/"
          f"not attempted/deferred), {n_err} item(s) → error_log, {n_sheet} → notes_sheet"
          + (f", ticked {label} in progress.md" if ticked else f" (not ticked: below {passmark:.0%})"))


def check_attempt(u: dict, att: Path, by_label: dict[str, Path], template: str, manifest: Manifest, args,
                  passmark: float) -> int:
    """Check one scanned attempt (skipped when unchanged). -> outcome.DONE, FAILED, or STOPPED (quota or hand-off)."""
    label = attempt_label(att, set(by_label))
    if not label:
        print(f"  ? {u['code']}: {att.name}: no lecture label in the name (expected recall_L<n>.pdf)")
        return outcome.DONE
    h, key = file_hash(att), f"{u['code']}:{att.name}"
    out = unit_path(u, "recall_checks") / f"{u['code']}_{att.stem}.md"
    if not args.force and out.exists() and manifest.done(key, h):
        return outcome.DONE
    recall_file = unit_path(u, "recall") / f"{u['code']}_{label}.md"
    print(f"  {u['code']} {label}: checking {att.name}" + ("" if recall_file.exists() else " (no recall file yet)"))
    if args.dry_run:
        return outcome.DONE
    try:
        md, data, why = ask(u, label, att, by_label[label], recall_file, template)
    except gemini.DailyQuotaExhausted as e:
        print(f"STOPPED: {e}")
        return outcome.STOPPED
    except (RuntimeError, OSError) as e:           # the AI failed even after its retries: the next attempt still runs
        return outcome.fail("grade_recall", f"{u['code']} {att.name}", e)
    when = datetime.fromtimestamp(att.stat().st_mtime, TZ).strftime("%Y-%m-%d")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(check_note(u, label, att, by_label[label], md, data, when), "utf-8")
    if not data:                       # no usable summary: keep the text, but don't file it as done
        print(f"    WARN {out.name}: the reply's summary was unusable twice ({why}), so no score, error-log "
              "entries or tick. Saved as is; it is checked again on the next run.")
        return outcome.FAILED
    manifest.mark(key, h, out=str(out), score=score(data))
    file_result(u, att, label, data, out, when, passmark)
    return outcome.DONE


def main() -> int:
    """-> outcome.DONE, FAILED (some attempt failed) or STOPPED (quota or hand-off; the rest waits)."""
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-sat", action="store_true", help=ALLOW_SAT_HELP)
    ap.add_argument("--unit", nargs="*")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    template = (PROMPTS / "grade_recall.md").read_text("utf-8")
    passmark = float(load_yaml(CONFIG / "study_plan.yaml").get("recall_pass", 0.6))
    manifest = Manifest("recall_checks")
    codes = []
    for u in work_units(args.unit, args.allow_sat):
        if not (u.get("sources") or {}).get("recall_attempts"):
            u.setdefault("sources", {})["recall_attempts"] = [DEFAULT_GLOB]
        labels = lecture_labels(find_sources(u, "lectures"))
        by_label = {lab: p for p, lab in labels.items()}
        for att in find_sources(u, "recall_attempts"):
            codes.append(check_attempt(u, att, by_label, template, manifest, args, passmark))
            if codes[-1] == outcome.STOPPED:
                break
        if codes and codes[-1] == outcome.STOPPED:
            break
    if not args.dry_run:
        dashboard()
    return outcome.worst(codes)


if __name__ == "__main__":
    sys.exit(main())
