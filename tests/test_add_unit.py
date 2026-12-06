"""pipeline.py add-unit (review 2026-12-02: hand-written YAML was the first setup blocker): a few answers become a
valid unit config, the lectures are found from the slides folder, and nothing is overwritten by accident."""
from __future__ import annotations

import json

import pymupdf
import yaml

from pipeline_academic import common, pipeline


def slides(folder, n=2):
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(1, n + 1):
        doc = pymupdf.open()
        doc.new_page().insert_text((72, 72), f"Week {i}: cells")
        doc.save(str(folder / f"Week {i} slides.pdf"))


def add(*extra) -> int:
    return pipeline.main(["add-unit", "--code", "biol1007", "--name", "From Molecules to Ecosystems",
                          "--exam", "2099-06-14T09:00", *extra])


def test_a_unit_from_a_slides_folder_inside_the_coursework_folder(sandbox, capsys):
    slides(sandbox["onedrive"] / "BIOL1007" / "Lectures")
    assert add("--slides", str(sandbox["onedrive"] / "BIOL1007" / "Lectures"), "--json") == 0
    answer = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert answer["outcome"] == "done" and answer["config"] == "2099_s1_biol1007.yaml"
    cfg = yaml.safe_load((sandbox["config"] / "units" / "2099_s1_biol1007.yaml").read_text("utf-8"))
    assert cfg["code"] == "BIOL1007" and cfg["onedrive_folder"] == "BIOL1007"
    assert cfg["sources"]["lectures"] == ["Lectures/**/*.pdf"] and cfg["exam"]["conditions"] == "Closed book"
    u = common.load_units(["BIOL1007"])[0]
    assert [p.name for p in common.find_sources(u, "lectures")] == ["Week 1 slides.pdf", "Week 2 slides.pdf"]


def test_slides_outside_the_coursework_folder_stay_where_they_are(sandbox, tmp_path):
    elsewhere = tmp_path / "Downloads" / "bio [2099]"            # glob characters in the name are escaped
    slides(elsewhere, 3)
    assert add("--slides", str(elsewhere), "--notes", "sheet", "--sheets", "2") == 0
    u = common.load_units(["BIOL1007"])[0]
    assert len(common.find_sources(u, "lectures")) == 3
    assert u["exam"]["notes_sheet"] == "2 x A4 double-sided" and u["exam"]["conditions"].startswith("Restricted")


def test_without_a_slides_folder_the_unit_gets_one(sandbox):
    assert add("--student", "a first-year biology student") == 0
    assert common.student(common.load_units(["BIOL1007"])[0]) == "a first-year biology student"
    assert (sandbox["onedrive"] / "biol1007" / "lectures").is_dir()


def test_an_existing_unit_is_never_replaced_by_accident(sandbox, capsys):
    assert add() == 0
    assert add("--json") == 1
    assert "already exists" in capsys.readouterr().out
    assert add("--force", "--notes", "open") == 0
    assert common.load_units(["BIOL1007"])[0]["exam"]["conditions"] == "Open book"


def test_a_wrong_exam_time_is_explained(sandbox, capsys):
    assert pipeline.main(["add-unit", "--code", "BIOL1007", "--name", "x", "--exam", "14/06/2099"]) == 1
    assert "isn't a date and time like 2027-06-14T09:00" in capsys.readouterr().out
    assert not list((sandbox["config"] / "units").glob("*.yaml"))


def test_the_new_unit_refreshes_like_any_other(sandbox, capsys):
    """The minimal path a new student takes: add a unit, then Update my plan (the zero-AI core steps)."""
    from datetime import date, timedelta
    slides(sandbox["onedrive"] / "BIOL1007" / "Lectures")
    exam = (date.today() + timedelta(days=21)).isoformat()
    assert pipeline.main(["add-unit", "--code", "BIOL1007", "--name", "Bio", "--exam", f"{exam}T09:00",
                          "--slides", str(sandbox["onedrive"] / "BIOL1007" / "Lectures")]) == 0
    res = pipeline.run_steps([(s, []) for s in pipeline.REFRESH], echo=False)
    assert all(r["code"] == 0 for r in res), [r["step"] for r in res if r["code"]]
    assert "2 untested" in capsys.readouterr().err                # knowledge_gaps found both lectures


def test_asks_in_a_terminal_for_what_is_missing(tmp_path, monkeypatch, capsys):
    """The docs say add-unit asks; with no options in a terminal it now does (it used to exit with a usage error)."""
    from pipeline_academic import add_unit
    monkeypatch.setattr(add_unit.sys.stdin, "isatty", lambda: True, raising=False)
    answers = iter(["abcd1009", "Signals and Systems", "next June", "2099-06-14T09:00", "sheet", ""])
    assert add_unit.main([], read=lambda prompt: next(answers)) == 0
    out = capsys.readouterr().out
    assert "isn't a date and time" in out and "ok ABCD1009 Signals and Systems" in out


def test_without_a_terminal_it_says_what_is_missing(monkeypatch, capsys):
    import pytest

    from pipeline_academic import add_unit
    monkeypatch.setattr(add_unit.sys.stdin, "isatty", lambda: False, raising=False)
    with pytest.raises(SystemExit):
        add_unit.main(["--code", "ABCD1009"])
    assert "--name, --exam" in capsys.readouterr().err
