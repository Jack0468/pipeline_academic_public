"""paths.py layouts, migrate_vault.py (plan, apply, rollback) and check_vault.py on a throwaway vault.

Ported from the scratch suite (test_vault_layout).
"""
from __future__ import annotations

import pytest

from pipeline_academic import check_vault, common, paths, scaffold_vault
from pipeline_academic import migrate_vault as mv

CONFIG = """code: ABCD1002
name: Example unit
session: 2099_sc1
onedrive_folder: t
exam:
  start: 2099-11-19T17:00
  reading_min: 10
  writing_min: 120
  venue: Hall
  conditions: OPEN book
  materials: [Calculator]
"""
ID = "2099_sc1_abcd1002"


def files() -> dict[str, str]:
    return {
        "_unit.md": f"---\nunit: ABCD1002\nsource: pipeline_academic\n---\n# Hub\n\n## Working files\n"
                    f"- [[units/{ID}/exam_plan|Exam plan]]\n- [[units/{ID}/_unit_outline|Outline]]\n\n"
                    "## Lecture tracker\n| [pdf](file:///C:/gone/Lecture1.pdf) |\n",
        "exam_plan.md": f"---\nunit: ABCD1002\ntype: exam plan\nauthors:\n  - me\n---\nSee "
                        f"[[units/{ID}/handbook#Top|book]], [[units/{ID}/worked_examples_LAN\\|LAN]], "
                        f"[[units/{ID}/handbook.pdf|pdf]] and [[handbook]]. Maths [[1, 2]].\n",
        "notes_sheet.md": "---\nunit: ABCD1002\nsource: handwritten\n---\n",
        "_unit_outline.md": "---\nsource: usyd\n---\n# Outline\n",
        "canvas.md": "---\r\nsource: canvas\r\n---\r\n# Canvas\r\n",
        "exam_intel.md": "---\nunit: ABCD1002\ntype: exam intel\nsource: ai\n---\n",
        "handbook.md": "---\nunit: ABCD1002\nsource: handbook\n---\n# Book\n",
        "handbook.pdf": "PDF",
        "handbook_draft_superseded_2099-01-01.md": f"old [[units/{ID}/handbook]]\n",
        "worked_examples.md": "---\nunit: ABCD1002\ntype: worked examples\nsource: ai\n---\n",
        "worked_examples_types.md": "---\nunit: ABCD1002\ntype: worked-example types\nauthors: [me]\n---\n",
        "worked_examples_LAN.md": "---\nunit: ABCD1002\ntype: practice sheet\nsource: ai\n---\n",
        "ABCD1002_worked_examples.pdf": "PDF",
        "ABCD1002_LAN_worked_examples.pdf": "PDF",
        "recall/ABCD1002_L1.md": "---\nunit: ABCD1002\nsource: ai\n---\n",
        "practice/error_log.md": "---\nunit: ABCD1002\nsource: handwritten\n---\n",
        "slides/Lecture1.pdf": "PDF",
    }


@pytest.fixture
def vault(sandbox):
    (sandbox["config"] / "units" / f"{ID}.yaml").write_text(CONFIG, "utf-8")
    u = common.load_units()[0]
    root = common.vault_unit_dir(u)
    for rel, text in files().items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))
    (sandbox["vault"] / ".obsidian").mkdir()
    (sandbox["vault"] / ".obsidian" / "app.json").write_text("{}", "utf-8")
    other = sandbox["vault"] / "units" / "other" / "note.md"
    other.parent.mkdir(parents=True)
    other.write_text(f"[[units/{ID}/handbook]]", "utf-8")
    return u, root, other


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_layout_routing(vault):
    u, root, _ = vault
    assert common.unit_path(u, "handbook") == root / "handbook.md"                       # layout 1 is the default
    assert common.unit_path(dict(u, vault_layout=2), "handbook") == root / "exam_room" / "handbook.md"
    assert common.unit_path(u, "worked_examples_pdf").name == "ABCD1002_worked_examples.pdf"
    link = common.unit_link(dict(u, vault_layout=2), "intel", "x", table=True)
    assert link == f"[[units/{ID}/reference/exam_intel\\|x]]"


def test_migrate_check_and_rollback(vault):
    u, root, other = vault
    before = snapshot(root)
    times = {r: (root / r).stat().st_mtime for r in before}

    moves, unplaced = mv.plan_moves(u, root)
    assert not unplaced
    assert moves["handbook_draft_superseded_2099-01-01.md"].startswith("_archive/")
    assert moves["ABCD1002_LAN_worked_examples.pdf"] == "practice/worked_examples_LAN.pdf"
    assert "exam_plan.md" not in moves and "_unit.md" not in moves
    edits, _ = mv.plan_edits(u, root, moves)
    mv.apply(u, root, moves, edits, ["test"])

    u2 = common.load_units()[0]
    plan_bytes = (root / "exam_plan.md").read_bytes()
    plan = plan_bytes.decode("utf-8")
    assert paths.layout(u2) == 2                                               # the config now says layout 2
    assert f"[[units/{ID}/exam_room/handbook#Top|book]]" in plan               # heading and label kept
    assert f"[[units/{ID}/practice/worked_examples_LAN\\|LAN]]" in plan         # table links stay escaped
    assert f"[[units/{ID}/exam_room/handbook.pdf|pdf]]" in plan and f"[[units/{ID}/exam_room/handbook]]" in plan
    assert "[[1, 2]]" in plan                                                  # maths that looks like a link
    assert other.read_text("utf-8") == f"[[units/{ID}/handbook]]"              # other units are never edited
    assert (root / "reference/canvas.md").read_bytes().startswith(b"---\r\nunit: ABCD1002\r\ntype: canvas record\r\n")
    hub = (root / "_unit.md").read_text("utf-8")
    assert "slides/Lecture1.pdf\\|pdf]]" in hub                                # dead slide links repaired
    assert "exam_room/handbook|Exam handbook" in hub                           # missing entries added
    assert "Error log" not in hub                                              # not when a target is missing
    assert (root / "exam_room/handbook.md").stat().st_mtime == times["handbook.md"]
    assert (root / "_archive/handbook_draft_superseded_2099-01-01.md").read_bytes() == \
        before["handbook_draft_superseded_2099-01-01.md"]
    fails, _ = check_vault.check_unit(u2)
    assert not fails, fails[:3]

    (root / "stray.md").write_text("x", "utf-8")
    (root / "exam_room" / "handbook_previous.md").write_text("x", "utf-8")
    found = " ".join(check_vault.check_unit(u2)[0])
    assert "stray.md is loose" in found and "superseded" in found and "missing" in found
    (root / "stray.md").unlink()
    (root / "exam_room" / "handbook_previous.md").unlink()
    (root / "exam_plan.md").write_text(plan.replace("[[1, 2]]", f"[[units/{ID}/nowhere]]"), "utf-8")
    assert any("points at nothing" in m for m in check_vault.check_unit(u2)[0])

    with pytest.raises(SystemExit):                    # refuses to lose edits made after the migration
        mv.rollback(u2, force=False)
    assert (root / "exam_room/handbook.md").exists()
    (root / "exam_plan.md").write_bytes(plan_bytes)
    mv.rollback(u2, force=False)
    assert snapshot(root) == before                                            # byte for byte
    assert paths.layout(common.load_units()[0]) == 1                           # and the config


def test_a_new_layout_2_hub_uses_the_standard_paths(vault):
    u, _, _ = vault
    hub = scaffold_vault.unit_hub(dict(u, vault_layout=2), [], [], [], {})
    assert "type: unit hub" in hub and "reference/unit_outline|" in hub
