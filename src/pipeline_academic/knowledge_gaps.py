"""What you don't know yet, per lecture: the evidence from your own attempts, in one table. Zero AI calls.

    python scripts/knowledge_gaps.py [--unit ABCD1003]       writes practice/knowledge_gaps.md for each upcoming unit

Evidence, per lecture label (L1, L6a, ...):
  - recall: the latest recall check's score (recall_checks/*.md, from grade_recall.py)
  - practice: marks lost and available on mock and practice questions, traced to lectures through each question's
    `*Source: L<n> p<page>*` line (state/practice_check_data/, from grade_practice.py)
  - errors: error-log lines that name the lecture

Status: gap (below 50%), shaky (below 75%), solid, or untested (no evidence: not the same as known). Only your own
attempts count. Assignment and quiz marks are left out on purpose: work done with AI help is not evidence of what you
can do in an exam.

Used by build_cheatsheet.py (full detail for gaps, a one-line reminder for solid topics: the sheet holds what you
don't know, docs/IDEAS_RESEARCH.md) and readable by you and Claude when planning blocks.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime

from pipeline_academic.common import ALLOW_SAT_HELP, STATE, TZ, find_sources, lecture_labels, unit_path, work_units
from pipeline_academic.fsutil import atomic_write_text
from pipeline_academic.vault import paper
from pipeline_academic.vault.markdown import front_matter

GAP, SHAKY = 0.50, 0.75
LABEL = re.compile(r"\bL(\d{1,2}[a-f]?)\b")


@dataclass
class Evidence:
    label: str
    recall: float | None = None           # latest recall-check score, 0-1
    recall_date: str = ""
    lost: float = 0.0                      # practice marks lost on questions citing this lecture
    available: float = 0.0
    errors: int = 0
    questions: set[str] = field(default_factory=set)

    @property
    def practice(self) -> float | None:
        return 1 - self.lost / self.available if self.available else None

    @property
    def mastery(self) -> float | None:
        """The weaker of the two measures: either one failing is a gap."""
        known = [x for x in (self.recall, self.practice) if x is not None]
        return min(known) if known else None

    @property
    def status(self) -> str:
        m = self.mastery
        if m is None:
            return "shaky" if self.errors else "untested"
        return "gap" if m < GAP else "shaky" if m < SHAKY or self.errors >= 3 else "solid"


def lectures_cited(text: str) -> list[str]:
    """Lecture labels in a question's *Source:* lines ('L6', 'L7a'), in order, once each."""
    out: list[str] = []
    for line in re.findall(r"(?m)^\*Source:.*$", text):
        for m in LABEL.findall(line):
            if f"L{m}" not in out:
                out.append(f"L{m}")
    return out


def collect(u: dict, labels: list[str]) -> dict[str, Evidence]:
    ev = {lab: Evidence(lab) for lab in labels}

    def get(lab: str) -> Evidence:
        return ev.setdefault(lab, Evidence(lab))

    checks = unit_path(u, "recall_checks")
    for p in sorted(checks.glob("*.md")) if checks.is_dir() else []:
        fm = front_matter(p.read_text("utf-8"))
        m = re.match(r"(\d+)%", fm.get("score", ""))
        if m and fm.get("lecture") and fm.get("attempt_date", "") >= get(fm["lecture"]).recall_date:
            e = get(fm["lecture"])
            e.recall, e.recall_date = int(m.group(1)) / 100, fm.get("attempt_date", "")

    for p in sorted((STATE / "practice_check_data" / u["id"]).glob("*.json")):
        d = json.loads(p.read_text("utf-8"))
        mock = re.match(r"mock exam (\d+)", str(d.get("reference", "")))
        sol = unit_path(u, "practice") / f"mock_exam_{mock.group(1)}_solutions.md" if mock else None
        blocks = paper.question_blocks(sol.read_text("utf-8")) if sol and sol.exists() else {}
        for part in d.get("parts", []):
            q = re.match(r"\D*(\d+)", str(part.get("id", "")))
            cited = lectures_cited(blocks.get(int(q.group(1)), "")) if q else []
            mx, aw = part.get("max"), part.get("awarded")
            if not cited or not isinstance(mx, (int, float)) or not mx:
                continue
            for lab in cited:                       # a question citing two lectures counts against both
                e = get(lab)
                e.available += mx
                e.lost += mx - (aw if isinstance(aw, (int, float)) else 0)
                e.questions.add(f"mock {mock.group(1)} Q{q.group(1)}")

    log = unit_path(u, "error_log")
    if log.exists():
        for line in log.read_text("utf-8").splitlines():
            if line.startswith(("- ", "| ")) and not re.match(r"^\|[\s:|-]+\|$", line):
                for lab in {f"L{m}" for m in LABEL.findall(line)}:
                    get(lab).errors += 1
    return ev


def _pct(x: float | None) -> str:
    return "-" if x is None else f"{x:.0%}"


ORDER = {"gap": 0, "shaky": 1, "untested": 2, "solid": 3}


def render(u: dict, ev: dict[str, Evidence], today: str) -> str:
    rows = sorted(ev.values(), key=lambda e: (ORDER[e.status], e.mastery if e.mastery is not None else 1, e.label))
    count = {s: sum(1 for e in rows if e.status == s) for s in ORDER}
    L = ["---", f"unit: {u['code']}", "type: knowledge gaps", "source: generated",
         "generator: pipeline_academic/scripts/knowledge_gaps.py", f"updated: {today}", "share: never", "---", "",
         f"# {u['code']} knowledge gaps", "",
         "> [!info] Generated from your own recall and practice checks and your error log (not assignments). "
         "Untested is not the same as known: test those first. Re-run `python scripts/knowledge_gaps.py`.", "",
         f"{count['gap']} gap, {count['shaky']} shaky, {count['untested']} untested, {count['solid']} solid.", "",
         "| Lecture | Status | Recall (latest) | Practice marks | Errors logged | Questions |",
         "|---|---|---|---|---|---|"]
    for e in rows:
        practice = f"{_pct(e.practice)} of {e.available:g}" if e.available else "-"
        recall = f"{_pct(e.recall)} ({e.recall_date})" if e.recall is not None else "-"
        L.append(f"| {e.label} | {e.status} | {recall} | {practice} | {e.errors or '-'} | "
                 f"{', '.join(sorted(e.questions)) or '-'} |")
    return "\n".join(L) + "\n"


def summary(ev: dict[str, Evidence]) -> str:
    """One line per lecture for a model's context (the cheat-sheet draft)."""
    return "\n".join(f"- {e.label}: {e.status} (recall {_pct(e.recall)}, practice {_pct(e.practice)}, "
                     f"{e.errors} error-log line(s))" for e in sorted(ev.values(), key=lambda e: e.label))


def for_unit(u: dict) -> dict[str, Evidence]:
    lec = find_sources(u, "lectures")
    labels = lecture_labels(lec)
    return collect(u, [labels[p] for p in lec])


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-sat", action="store_true", help=ALLOW_SAT_HELP)
    ap.add_argument("--unit", nargs="*")
    a = ap.parse_args()
    today = f"{datetime.now(TZ):%Y-%m-%d}"
    for u in work_units(a.unit, a.allow_sat):
        ev = for_unit(u)
        out = unit_path(u, "knowledge_gaps")
        atomic_write_text(out, render(u, ev, today))
        n = {s: sum(1 for e in ev.values() if e.status == s) for s in ORDER}
        print(f"  {u['code']}: {n['gap']} gap, {n['shaky']} shaky, {n['untested']} untested, {n['solid']} solid "
              f"-> {out.name}")


if __name__ == "__main__":
    main()
