"""Patterns in your own results: how you do by kind of assessment, coursework against exams, and units with a final
exam against units without one. Reads results.xlsx read-only; zero AI calls.

    python scripts/results_insights.py          -> <PIPELINE_PRIVATE>/results_insights.md (never exported)

Private by design: the report goes only to your private folder (the vault's _pipeline/ by default) with share: never,
and the console shows counts, never a mark.

What it can and can't tell you. Every unit is one data point, so with a few dozen units only large, consistent
differences mean anything: the report gives each comparison with its n and its spread and runs no significance tests.
Units differ in difficulty, level, workload and marking, so a pattern is a question to look into, not a cause. Work
done with AI help says little about what you can do alone: list those tasks in <PIPELINE_CONFIG>/analysis.yaml and
they are reported apart:

    ai_assisted:                    # sheet name (or unit code) -> task names, as in the sheet
      2026-sc2-abcd1002: [Quiz 1, Quiz 2]
    exclude_sheets: [TEMPLATE]
"""
from __future__ import annotations

import re
import statistics
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from pipeline_academic.common import CONFIG, TZ, expand, load_yaml, locked_copy
from pipeline_academic.fsutil import atomic_write_text
from pipeline_academic.paths import PRIVATE_DIR

CODE = re.compile(r"([A-Za-z]{4}\d{4})")
KINDS = [            # first match wins; checked against the task name in lower case
    ("mid-semester test", r"\bmid|\btest\b"),       # before the final exam: "Mid-semester exam" is not the final
    ("final exam", r"\bfinal\b|\bexam(ination)?\b"),
    ("quiz", r"\bquiz"),
    ("lab", r"\blab|practical|prac\b"),
    ("tutorial", r"\btut"),
    ("presentation", r"present|\bpitch|\bviva|\binterview"),
    ("assignment or project", r"assign|project|report|essay|homework|\bhw\b|design|proposal|portfolio"),
]


@dataclass
class Task:
    sheet: str
    code: str
    name: str
    kind: str
    weight: float
    fraction: float           # mark / out of
    ai: bool = False


def kind_of(name: str) -> str:
    low = name.lower()
    return next((k for k, rx in KINDS if re.search(rx, low)), "other")


def header(ws, first: str) -> tuple[int, list[str]] | None:
    for r in range(1, 11):
        h = [str(c.value or "").strip().lower() for c in ws[r]]
        if first in h:
            return r, h
    return None


def sheet_tasks(ws, ai_names: set[str]) -> list[Task]:
    """Recorded tasks of one unit sheet (task | weight | mark | out of); empty if it is not a unit sheet."""
    found = header(ws, "task")
    if not found or not {"weight", "mark", "out of"} <= set(found[1]):
        return []
    r0, h = found
    col = {k: h.index(k) for k in ("task", "weight", "mark", "out of")}
    m = CODE.search(ws.title)
    code = m.group(1).upper() if m else ws.title
    out = []
    for row in ws.iter_rows(min_row=r0 + 1, values_only=True):
        name, w, mark, of = (row[col[k]] if col[k] < len(row) else None for k in ("task", "weight", "mark", "out of"))
        if not isinstance(name, str) or not name.strip():
            continue
        if not all(isinstance(x, (int, float)) for x in (w, mark, of)) or not of:
            continue                     # not marked yet
        out.append(Task(ws.title, code, name.strip(), kind_of(name), float(w), mark / of,
                        name.strip().lower() in ai_names))
    return out


def unit_marks(ws) -> dict[str, float]:
    """Final unit marks from the totals sheet (unit | ... | mark)."""
    found = header(ws, "unit")
    if not found or "mark" not in found[1]:
        return {}
    r0, h = found
    iu, im = h.index("unit"), h.index("mark")
    out = {}
    for row in ws.iter_rows(min_row=r0 + 1, values_only=True):
        m = CODE.search(str(row[iu] or ""))
        if m and isinstance(row[im], (int, float)):
            out[m.group(1).upper()] = float(row[im])
    return out


def describe(xs: list[float]) -> str:
    """'71% (n 8, 58-84%)': mean with n and the range, nothing that pretends to more precision."""
    if not xs:
        return "-"
    rng = f", {min(xs):.0%}-{max(xs):.0%}" if len(xs) > 1 else ""
    return f"{statistics.mean(xs):.0%} (n {len(xs)}{rng})"


def weighted(ts: list[Task]) -> float | None:
    w = sum(t.weight for t in ts)
    return sum(t.weight * t.fraction for t in ts) / w if w else None


def analyse(tasks: list[Task], finals: dict[str, float]) -> dict:
    honest = [t for t in tasks if not t.ai]
    by_unit: dict[str, list[Task]] = {}
    for t in honest:
        by_unit.setdefault(t.code, []).append(t)
    kinds = {}
    for k in [k for k, _ in KINDS] + ["other"]:
        per_unit = [weighted([t for t in ts if t.kind == k]) for ts in by_unit.values()]
        per_unit = [x for x in per_unit if x is not None]
        if per_unit:
            kinds[k] = per_unit
    gaps = []                                   # coursework minus final exam, units that have both
    for ts in by_unit.values():
        cw = weighted([t for t in ts if t.kind != "final exam"])
        ex = weighted([t for t in ts if t.kind == "final exam"])
        if cw is not None and ex is not None:
            gaps.append(cw - ex)
    with_exam = {t.code for t in tasks if t.kind == "final exam"}
    has_sheet = {t.code for t in tasks}
    finals_exam = [finals[c] / 100 for c in finals if c in has_sheet and c in with_exam]
    finals_none = [finals[c] / 100 for c in finals if c in has_sheet and c not in with_exam]
    return {"kinds": kinds, "gaps": gaps, "finals_exam": finals_exam, "finals_none": finals_none,
            "units": len(by_unit), "tasks": len(honest), "ai": [t for t in tasks if t.ai]}


def render(a: dict, today: str) -> str:
    L = [
        "---",
        "type: results insights",
        "source: generated",
        "generator: pipeline_academic/scripts/results_insights.py",
        f"updated: {today}",
        "share: never",
        "---",
        "",
        "# Patterns in your results",
        "",
        "> [!info] Private: never exported. Each unit is one data point: read a difference as a question to look "
        "into, not a cause. Means with n and the range; no significance tests.",
        "",
        f"{a['units']} unit(s) with marked tasks, {a['tasks']} task(s); {len(a['ai'])} AI-assisted task(s) reported "
        "apart.",
        "",
        "## By kind of assessment",
        "(each unit's weighted mark for that kind, then the mean over units)",
        "",
        "| Kind | Your mark |",
        "|---|---|",
    ]
    L += [f"| {k} | {describe(v)} |" for k, v in a["kinds"].items()] or ["| - | - |"]
    gaps = a["gaps"]
    L += ["", "## Coursework against the final exam", "(coursework mark minus exam mark, per unit with both)", ""]
    if gaps:
        better = sum(1 for g in gaps if g > 0)
        L += [f"Mean difference {statistics.mean(gaps):+.0%} (n {len(gaps)}, {min(gaps):+.0%} to {max(gaps):+.0%}); "
              f"coursework was higher in {better} of {len(gaps)} unit(s)."]
    else:
        L += ["Not enough units with both marked yet."]
    L += ["", "## Units with and without a final exam", "(final unit marks)", "",
          f"- with a final exam: {describe(a['finals_exam'])}", f"- without one: {describe(a['finals_none'])}"]
    if a["ai"]:
        L += ["", "## Reported apart: AI-assisted tasks", "Not evidence of what you can do alone (analysis.yaml).", ""]
        L += [f"- {t.code} {t.name} ({t.kind})" for t in a["ai"]]
    return "\n".join(L) + "\n"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    import openpyxl
    cfg = load_yaml(CONFIG / "targets.yaml")
    extra = load_yaml(CONFIG / "analysis.yaml") if (CONFIG / "analysis.yaml").exists() else {}
    ai = {
        str(k).lower(): {str(t).strip().lower() for t in v or []} for k, v in (extra.get("ai_assisted") or {}).items()
    }
    skip = {str(s) for s in extra.get("exclude_sheets") or []}
    with locked_copy(Path(expand(cfg["results_xlsx"]))) as copy:
        wb = openpyxl.load_workbook(copy, data_only=True)
    finals = unit_marks(wb[cfg["results_total_sheet"]]) if cfg["results_total_sheet"] in wb.sheetnames else {}
    tasks = []
    for ws in wb.worksheets:
        if ws.title in skip or ws.title == cfg["results_total_sheet"]:
            continue
        m = CODE.search(ws.title)
        names = ai.get(ws.title.lower(), set()) | (ai.get(m.group(1).lower(), set()) if m else set())
        tasks += sheet_tasks(ws, names)
    a = analyse(tasks, finals)
    out = PRIVATE_DIR / "results_insights.md"
    atomic_write_text(out, render(a, f"{datetime.now(TZ):%Y-%m-%d}"))
    print(f"  {a['units']} unit(s), {a['tasks']} marked task(s), {len(a['ai'])} AI-assisted apart -> {out}")


if __name__ == "__main__":
    main()
