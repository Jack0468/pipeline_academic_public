"""Add a unit without writing YAML: the questions a student can answer, written as config/units/<session>_<code>.yaml
(the reviews' first setup blocker, 2026-12-02). The Obsidian panel's "Add a unit" form runs this.

    python scripts/pipeline.py add-unit --code BIOL1007 --name "From Molecules to Ecosystems" \\
        --exam 2027-06-14T09:00 --writing 120 --notes closed --slides "~/OneDrive/uni/BIOL1007/Lectures"

--slides is the folder that holds the unit's lecture slides (PDFs; subfolders too). Inside your coursework folder
(ONEDRIVE_COURSEWORK) the unit's folder and the lecture glob are worked out from it; anywhere else it is used as it is.
Without it, the unit gets a folder <coursework>/<code>/lectures/ to put the slides in. Everything else (marks,
Canvas, OneNote, handwritten notes) can be added to the file later: config.example/units/ shows every field.
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import yaml

from pipeline_academic import unit_config
from pipeline_academic.paths import CONFIG, ONEDRIVE_COURSEWORK

NOTES = {
    "closed": ("Closed book", None),
    "open": ("Open book", None),
    "sheet": ("Restricted: your own notes sheet(s) only", "{n} x A4 double-sided"),
}


def session_of(exam: datetime) -> str:
    """'2027_s1' for an exam in January to June, '2027_s2' for July to December."""
    return f"{exam.year}_s{1 if exam.month <= 6 else 2}"


def locate(slides: Path | None, code: str, coursework: Path = ONEDRIVE_COURSEWORK) -> tuple[str, str, str]:
    """(the unit's folder under the coursework folder, the lecture glob, a note for the student)."""
    if slides is None:
        return code.lower(), "lectures/**/*.pdf", f"put the lecture slides in {coursework / code.lower() / 'lectures'}"
    s = slides.expanduser().resolve()
    try:
        rel = s.relative_to(coursework.expanduser().resolve())
    except ValueError:
        rel = None
    if rel is not None and rel.parts:
        inner = Path(*rel.parts[1:]).as_posix()
        if not inner:
            return rel.parts[0], "**/*[Ll]ecture*.pdf", ("the slides folder is the unit's own folder, so only PDFs "
                                                        "with 'lecture' in the name count as lectures")
        return rel.parts[0], f"{glob.escape(inner)}/**/*.pdf", ""
    return (code.lower(), f"{glob.escape(s.as_posix())}/**/*.pdf",
            "the slides stay where they are (outside the coursework folder)")


def unit_yaml(a, folder: str, lectures: str) -> str:
    conditions, sheet = NOTES[a.notes]
    exam = {"start": a.exam, "reading_min": a.reading, "writing_min": a.writing, "conditions": conditions}
    if a.marks:
        exam["total_marks"] = a.marks
    if sheet:
        exam["notes_sheet"] = sheet.format(n=a.sheets)
    if a.format:
        exam["format"] = a.format
    doc = {"code": a.code, "name": a.name, **({"student": a.student} if a.student else {}),
           "session": session_of(datetime.fromisoformat(a.exam)),
           "onedrive_folder": folder, "vault_layout": 2, "confidence": 3, "exam": exam,
           "sources": {"lectures": [lectures]}}
    head = ("# Written by `pipeline.py add-unit` (the panel's Add a unit). Edit freely: config.example/units/ shows\n"
            "# every field (marks and results, Canvas, OneNote, handwritten notes, the exam's scope and format).\n")
    return head + yaml.safe_dump(doc, sort_keys=False, allow_unicode=True)


def ask(a: argparse.Namespace, read=input) -> argparse.Namespace:
    """Ask in the terminal for the details not given as options (code, name, exam; then the optional ones)."""
    print("Add a unit: answer each question, or press Enter to keep the default in [brackets].")
    while not a.code:
        a.code = read("Unit code (for example BIOL1007): ").strip()
    while not a.name:
        a.name = read("Unit name: ").strip()
    while True:
        if a.exam:
            try:
                datetime.fromisoformat(a.exam)
                break
            except ValueError:
                print("  That isn't a date and time; type it like 2027-06-14T09:00 (24-hour time).")
        a.exam = read("Exam start, date and time (for example 2027-06-14T09:00): ").strip()
    if a.notes == "closed" and not a.asked_notes:
        notes = read("What may you bring: closed, open or sheet (your own notes sheet) [closed]: ").strip().lower()
        a.notes = notes if notes in NOTES else "closed"
    if a.slides is None:
        slides = read("The folder with the unit's lecture slides [Enter: make one in your coursework folder]: ")
        a.slides = Path(slides.strip().strip('"')).expanduser() if slides.strip() else None
    return a


def main(argv: list[str] | None = None, read=input) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="add-unit", description=__doc__.split("\n\n")[0])
    ap.add_argument("--code", help="the unit code, e.g. BIOL1007 (asked for when missing)")
    ap.add_argument("--name", help="the unit's name (asked for when missing)")
    ap.add_argument("--exam", help="the exam's start, e.g. 2027-06-14T09:00 (asked for when missing)")
    ap.add_argument("--writing", type=int, default=120, help="writing time in minutes (default 120)")
    ap.add_argument("--reading", type=int, default=10, help="reading time in minutes (default 10)")
    ap.add_argument("--notes", choices=sorted(NOTES), default="closed", help="what you may bring (default closed)")
    ap.add_argument("--sheets", type=int, default=1, help="with --notes sheet: how many A4 sheets (default 1)")
    ap.add_argument("--marks", type=float, help="the paper's total marks, if you know them (sets the exam pace)")
    ap.add_argument("--format", help='the paper\'s format, e.g. "20 multiple choice, 4 short answer"')
    ap.add_argument("--slides", type=Path, help="the folder with the unit's lecture slides")
    ap.add_argument("--student", help='who the AI writes for, e.g. "a second-year nursing student"')
    ap.add_argument("--force", action="store_true", help="replace an existing config for this unit")
    ap.add_argument("--json", action="store_true", help="one JSON answer on the last line")
    a = ap.parse_args(argv)
    a.asked_notes = "--notes" in (sys.argv[1:] if argv is None else argv)
    missing = [k for k in ("code", "name", "exam") if not getattr(a, k)]
    if missing:
        if a.json or not sys.stdin.isatty():      # the panel and scripts pass every option
            ap.error("needs " + ", ".join(f"--{k}" for k in missing) + " (run it in a terminal to be asked)")
        a = ask(a, read)
    a.code = a.code.strip().upper()

    def answer(ok: bool, **kw) -> int:
        if a.json:
            print(json.dumps({"command": "add-unit", "ok": ok, "outcome": "done" if ok else "failed", **kw}))
        return 0 if ok else 1
    try:
        datetime.fromisoformat(a.exam)
    except ValueError:
        print(f"  FAIL the exam time {a.exam!r} isn't a date and time like 2027-06-14T09:00")
        return answer(False, message=[f"the exam time {a.exam!r} isn't a date and time like 2027-06-14T09:00"])
    if datetime.fromisoformat(a.exam) > datetime.now() + timedelta(days=450):
        print(f"  WARN the exam is more than a year away ({a.exam}): check the year. The plan spreads study "
              "blocks from now until then.")
    folder, lectures, note = locate(a.slides, a.code)
    text = unit_yaml(a, folder, lectures)
    probs = unit_config.problems(yaml.safe_load(text))
    if probs:
        for p in probs:
            print(f"  FAIL {p}")
        return answer(False, message=probs)
    dst = CONFIG / "units" / f"{session_of(datetime.fromisoformat(a.exam))}_{a.code.lower()}.yaml"
    if dst.exists() and not a.force:
        msg = f"{dst.name} already exists: edit it, or add --force to replace it"
        print(f"  FAIL {msg}")
        return answer(False, message=[msg])
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(text, "utf-8")
    if a.slides is None:
        (ONEDRIVE_COURSEWORK / folder / "lectures").mkdir(parents=True, exist_ok=True)
    print(f"  ok {a.code} {a.name}: {dst.name}" + (f" ({note})" if note else ""))
    print("  Next: Update my plan (python scripts/pipeline.py refresh) makes its vault pages and study blocks.")
    return answer(True, config=dst.name, folder=folder, lectures=lectures, message=[note] if note else [])


if __name__ == "__main__":
    sys.exit(main())
