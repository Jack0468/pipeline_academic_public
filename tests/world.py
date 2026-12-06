"""A small synthetic world for golden-file tests: three units, their OneDrive folders, a vault and a results sheet.

Nothing here is real: unit codes are the example ones, marks are made up, and the "PDFs" are a few bytes each
(the commands under test only glob, hash and copy them).

    ABCD1001  layout 1, exam 2099-11-10: already sat at NOW, so it is frozen
    ABCD1003  layout 2, exam 2099-11-23: the main unit (recall files, a mock)
    ABCD1004  layout 1, exam 2099-11-26: the last exam
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from conftest import FIXTURES, SANDBOX
from pipeline_academic import common

NOW = datetime(2099, 11, 16, 10, 17, tzinfo=common.TZ)          # a Monday, between the first exam and the others


def frozen_datetime(now: datetime = NOW):
    """A datetime class whose now() is fixed. Patch it over a module's `datetime` name."""

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz) if tz else now.replace(tzinfo=None)

    return Frozen


def freeze(monkeypatch, *modules, now: datetime = NOW) -> None:
    fake = frozen_datetime(now)
    for m in modules:
        monkeypatch.setattr(m, "datetime", fake)


UNIT = """code: {code}
name: {name}
session: 2099_sc2
cp: 6
eihwam_weight: {w}
results_sheet: 2099-sc2-{low}
onedrive_folder: 2099_sc2_{low}
confidence: {conf}
{layout}assumptions:
  quiz 2: 0.75
exam:
  start: {start}
  reading_min: 10
  writing_min: 120
  total_marks: {total}
  venue: Example Hall
  seat: ""
  conditions: {conditions}
  materials: [Calculator]
  notes_sheet: {sheet}
  scope: all weeks
  format: ""
sources:
  lectures: ["canvas/Lectures/*Lecture*.pdf"]
  practice: ["canvas/Tutorials/*.pdf"]
"""

UNITS = [
    dict(code="ABCD1001", name="Example Signals", w=2, conf=3, layout="", start="2099-11-10T09:00", total=100,
         conditions="RESTRICTED open book", sheet="1 x A4 double-sided", lectures=3),
    dict(code="ABCD1003", name="Example Control", w=3, conf=2, layout="vault_layout: 2\n", start="2099-11-23T13:00",
         total=60, conditions="OPEN book", sheet="", lectures=4),
    dict(code="ABCD1004", name="Example Networks", w=3, conf=4, layout="", start="2099-11-26T17:00", total=100,
         conditions="RESTRICTED open book", sheet="1 x A4 double-sided", lectures=3),
]

RECALL = """---
unit: ABCD1003
type: recall
source: ai
slides: "{slides}"
---
# ABCD1003 L{n} recall

## Recall prompts
1. State the final value theorem (p. 3).
2. Where does the root locus start? (pp. 4, 6)

## Exam-style problems
1. A plant $P(s) = 1/(s+{n})$. Find the DC gain. [2 marks]
2. Design a P controller for a settling time of 1 s (pp. 7-8).
(a) Find the closed-loop pole. [3 marks]
(b) Find $k$. [5 marks]

> [!answer]- Answers
> 1. $1/{n}$ [2 marks]

## Common traps
- Forgetting the sign of the feedback (p. 9).
"""


def lecture_name(code: str, n: int) -> str:
    return f"{code}_Lecture_{n}.pdf"


def file_uri(p: Path) -> str:
    return "file:///" + quote(str(p).replace("\\", "/"), safe="/:")


def build(sandbox: dict[str, Path]) -> list[dict]:
    """Writes the world into the sandbox and returns the loaded units."""
    for spec in UNITS:
        low = spec["code"].lower()
        (sandbox["config"] / "units" / f"2099_sc2_{low}.yaml").write_text(UNIT.format(low=low, **spec), "utf-8")
        base = sandbox["onedrive"] / f"2099_sc2_{low}"
        (base / "canvas" / "Lectures").mkdir(parents=True)
        (base / "canvas" / "Tutorials").mkdir(parents=True)
        for n in range(1, spec["lectures"] + 1):
            (base / "canvas" / "Lectures" / lecture_name(spec["code"], n)).write_bytes(f"%PDF {low} L{n}".encode())
        (base / "canvas" / "Tutorials" / "Tutorial_1.pdf").write_bytes(f"%PDF {low} T1".encode())

    for name in ("study_plan.yaml", "targets.yaml"):
        text = (Path(__file__).parents[1] / "config.example" / name).read_text("utf-8")
        text = text.replace("start_date: 2027-02-23", "start_date: 2099-11-01")
        (sandbox["config"] / name).write_text(text, "utf-8")
    results_xlsx(sandbox["onedrive"] / "results.xlsx")

    units = common.load_units()
    u3 = next(u for u in units if u["code"] == "ABCD1003")
    recall = common.unit_path(u3, "recall")
    recall.mkdir(parents=True)
    lectures = common.find_sources(u3, "lectures")
    for n, pdf in enumerate(lectures[:2], 1):
        (recall / f"ABCD1003_L{n}.md").write_text(RECALL.format(n=n, slides=file_uri(pdf)), "utf-8")
    practice = common.unit_path(u3, "practice")
    practice.mkdir(parents=True)
    for name in ("mock_exam_1.md", "mock_exam_1_solutions.md"):
        text = (FIXTURES / "share" / name).read_text("utf-8").replace("TEST1001", "ABCD1003")
        # an unpaced heading, so pace_recall has something to do
        text = re.sub(r"\((\d+) marks?, \d+ min\)", r"(\1 marks)", text)
        (practice / name).write_text(text, "utf-8")
    return units


def results_xlsx(path: Path) -> None:
    """A made-up results workbook: completed units and one sheet per configured unit."""
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "TOTAL-MARKS"
    ws.append(["Unit", "cp", "Course lv", "Mark"])
    for row in (["XMPL1001", 6, 1, 71], ["XMPL2001", 6, 2, 76], ["XMPL2002", 6, 2, 68], ["XMPL3001", 6, 3, 81]):
        ws.append(row)
    for spec in UNITS:
        s = wb.create_sheet(f"2099-sc2-{spec['code'].lower()}")
        s.append(["Notes for this unit"])                       # the header is not always on row 1
        s.append(["Task", "is Hurdle", "Weight", "Mark", "Out of"])
        s.append(["Quiz 1", "no", 0.1, 8, 10])
        s.append(["Quiz 2", "no", 0.1, None, 10])
        s.append(["Assignment 1", "no", 0.2, 15.5, 20])
        s.append(["Final exam", "yes", 0.6, None, 100])
    wb.save(path)


# --- snapshots ---------------------------------------------------------------------------------------------------

TEXT = {".md", ".ics", ".json", ".css", ".gitignore", ".csv", ".txt", ".yaml", ".py"}


def normalise(text: str) -> str:
    """Make sandbox paths stable: the temp folder differs on every run."""
    for form in (str(SANDBOX), str(SANDBOX).replace("\\", "/"), quote(str(SANDBOX).replace("\\", "/"), safe="/:")):
        text = text.replace(form, "<SANDBOX>")
    return text


def snapshot(*roots: Path) -> dict[str, str]:
    """{path relative to the sandbox: normalised text, or 'binary <n> bytes'} for every file under the roots."""
    out = {}
    for root in roots:
        for p in sorted(root.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(SANDBOX).as_posix()
            if p.suffix in TEXT or p.name == ".gitignore":
                out[rel] = normalise(p.read_bytes().decode("utf-8"))
            else:
                out[rel] = f"binary {p.stat().st_size} bytes"
    return out


# A recorded .gitignore would be obeyed by git inside tests/golden/ and hide other recorded files: store it renamed.
GITIGNORE, STORED = ".gitignore", "gitignore.golden"


def to_disk(rel: str) -> str:
    return "/".join(STORED if part == GITIGNORE else part for part in rel.split("/"))


def from_disk(rel: str) -> str:
    return "/".join(GITIGNORE if part == STORED else part for part in rel.split("/"))


def compare_golden(name: str, snap: dict[str, str], update: bool) -> list[str]:
    """Compares a snapshot with tests/golden/<name>/; with update=True rewrites the golden files instead.
    Returns the differences, one line each."""
    root = Path(__file__).parent / "golden" / name
    if update:
        import shutil
        shutil.rmtree(root, ignore_errors=True)
        for rel, text in snap.items():
            p = root / to_disk(rel)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(text.encode("utf-8"))
        return []
    want = {from_disk(p.relative_to(root).as_posix()): p.read_bytes().decode("utf-8")
            for p in root.rglob("*") if p.is_file()}
    diffs = [f"missing output: {rel}" for rel in sorted(set(want) - set(snap))]
    diffs += [f"new output: {rel}" for rel in sorted(set(snap) - set(want))]
    diffs += [f"changed: {rel}" for rel in sorted(set(want) & set(snap)) if want[rel] != snap[rel]]
    return diffs


def marks_json(sandbox) -> dict:
    return json.loads((sandbox["state"] / "marks.json").read_text("utf-8"))
