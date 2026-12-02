"""The edits scripts make to your vault files: the append-once lines (error log, notes sheet, handbook to-dos, Canvas
feedback), the progress.md tick and counters, and the dashboards and weak points read from front matter.

Characterisation tests (REFACTOR_PLAN R0/R2): written against the code before vault/ledger.py, vault/progress.py
and vault/markdown.py replaced the copies, so they pin the exact bytes.
"""
from __future__ import annotations

from pipeline_academic import canvas_sync, common, grade_practice, grade_recall, progress
from pipeline_academic import gen_practice_exam as g

U = "utf-8"
LOG = "---\nunit: ABCD1003\ntype: error log\n---\n# ABCD1003 error log\n\n| Date | x |\n|---|---|\n"
SHEET = "---\nunit: ABCD1003\ntype: notes sheet\n---\n# Notes sheet\n\n## Formulas\n"


def setup_files(u, log=LOG, sheet=SHEET, handbook="# Book\n"):
    for key, text in (("error_log", log), ("notes_sheet", sheet), ("handbook", handbook)):
        p = common.unit_path(u, key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, "utf-8")


def read(u, key):
    return common.unit_path(u, key).read_text("utf-8")


RECALL = {"items": [{"n": 1, "verdict": "correct"}, {"n": 2, "verdict": "partial", "fix": "open-loop poles "},
                    {"n": 3, "verdict": "deferred", "fix": "4/(zeta wn) on the sheet"},
                    {"n": 4, "verdict": "wrong", "fix": "sign of feedback"}]}


def test_recall_errors_and_notes_sheet_lines(unit_cfg):
    u = unit_cfg
    setup_files(u)
    assert grade_recall.append_errors(u, "recall_L3", "L3", RECALL, "2099-11-16") == 2
    assert read(u, "error_log") == LOG.rstrip() + (
        "\n\n## From recall checks (appended by grade_recall.py)\n\n"
        "- 2099-11-16 · **L3 recall Q2** (partial): open-loop poles <!-- recall:recall_L3:2 -->\n"
        "- 2099-11-16 · **L3 recall Q4** (wrong): sign of feedback <!-- recall:recall_L3:4 -->\n")
    assert grade_recall.append_errors(u, "recall_L3", "L3", RECALL, "2099-11-16") == 2     # re-check replaces
    assert read(u, "error_log").count("recall:recall_L3:2") == 1
    assert grade_recall.append_notes_sheet(u, "recall_L3", "L3", RECALL) == 1
    assert read(u, "notes_sheet") == SHEET.rstrip() + (
        "\n\n## To add (from recall checks)\n\n- [ ] **L3 Q3**: 4/(zeta wn) on the sheet <!-- recall:recall_L3:3 -->\n")
    p = common.unit_path(u, "notes_sheet")
    p.write_text(p.read_text("utf-8").replace("- [ ]", "- [x]"), "utf-8")                  # you ticked it
    assert grade_recall.append_notes_sheet(u, "recall_L3", "L3", RECALL) == 0
    assert "- [x] **L3 Q3**" in read(u, "notes_sheet")                                     # kept, not added again


def test_a_missing_error_log_is_started_but_a_missing_notes_sheet_is_not(unit_cfg):
    """A check can run before the first refresh: its wrong and partial items must not be lost (live trial,
    2026-12-02), so the error log is started from the scaffold's template. The notes sheet is only for units with a
    restricted sheet, so it is still never created here."""
    assert grade_recall.append_errors(unit_cfg, "s", "L1", RECALL, "d") == 2
    log = common.unit_path(unit_cfg, "error_log").read_text("utf-8")
    assert log.startswith("---\nunit: ABCD1003\ntype: error log") and "<!-- recall:s:4 -->" in log
    assert grade_recall.append_notes_sheet(unit_cfg, "s", "L1", RECALL) == 0
    assert not common.unit_path(unit_cfg, "notes_sheet").exists()


PRACTICE = {"parts": [{"id": "Q1a", "verdict": "correct", "awarded": 2, "max": 2},
                      {"id": "Q1b", "verdict": "partial", "awarded": 1.5, "max": 3, "fix": "units of k"},
                      {"id": "Q2", "verdict": "wrong", "max": 1}],
            "habits": ["skipped the sketch"], "requests": ["put the Bode table on the handbook", "none", ""]}


def test_practice_log_and_handbook_requests(unit_cfg):
    u = unit_cfg
    setup_files(u)
    assert grade_practice.append_log(u, "mock_1", "mock exam 1", PRACTICE, "2099-11-16") == 3
    assert read(u, "error_log") == LOG.rstrip() + (
        "\n\n## From practice checks (appended by grade_practice.py)\n\n"
        "- 2099-11-16 · **mock exam 1 Q1b** (1.5/3): units of k <!-- practice:mock_1:Q1b -->\n"
        "- 2099-11-16 · **mock exam 1 Q2** (0/1):  <!-- practice:mock_1:Q2 -->\n"
        "- 2099-11-16 · **habit** (mock exam 1): skipped the sketch <!-- practice:mock_1:habit0 -->\n")
    assert grade_practice.append_requests(u, "mock_1", PRACTICE) == 1
    assert read(u, "handbook") == ("# Book\n\n## To add (requests from your notes)\n\n"
                                   "- [ ] put the Bode table on the handbook <!-- request:mock_1:0 -->\n")
    assert grade_practice.append_requests(u, "mock_1", PRACTICE) == 0


def test_canvas_marker_feedback_once(unit_cfg):
    u = unit_cfg
    setup_files(u)
    d = {"assignments": [
        {"name": "Assignment 1", "score": 15.5, "points": 20,
         "comments": [{"id": 7, "date": "2099-10-01", "text": "show the units"}]},
        {"name": "Quiz 1", "score": 10, "points": 10, "comments": [{"id": 8, "date": "x", "text": "full marks"}]},
        {"name": "Quiz 2", "score": None, "points": 10, "comments": [{"id": 9, "date": "x", "text": "not marked"}]}]}
    assert canvas_sync.seed_error_log(u, d) == 1
    assert read(u, "error_log") == LOG.rstrip() + (
        "\n\n## From Canvas marker feedback (appended by canvas_sync.py)\n\n"
        "- 2099-10-01 · **Assignment 1** (15.5/20), marker: show the units <!-- canvas:7 -->\n")
    assert canvas_sync.seed_error_log(u, d) == 0


PAGE = ("---\ntype: progress\n---\n# Progress\n\n## ABCD1001 · exam Tue 10 Nov 09:00\npractice_blocks_done:: 4\n"
        "mocks_done:: 1\n\n- [ ] L1 · [[ABCD1001_L1|recall]]\n\n## ABCD1003 · exam Mon 23 Nov 13:00\n"
        "practice_blocks_done:: 0\nmocks_done:: 2\n\n- [ ] L1 · [[ABCD1003_L1|recall]]\n"
        "- [x] L2 · [[ABCD1003_L2|recall]]\n- [ ] L10 · [[ABCD1003_L10|recall]]\n")


def test_progress_tick_and_counters(unit_cfg):
    u = unit_cfg
    progress.PAGE.parent.mkdir(parents=True, exist_ok=True)
    progress.PAGE.write_text(PAGE, "utf-8")
    assert grade_recall.tick(u, "L1") is True
    assert grade_recall.tick(u, "L1") is False                     # already ticked
    assert grade_recall.tick(u, "L9") is False
    assert grade_practice.bump(u, "practice") and grade_practice.bump(u, "mocks")
    before = "practice_blocks_done:: 0\nmocks_done:: 2\n\n- [ ] L1 · [[ABCD1003"
    after = "practice_blocks_done:: 1\nmocks_done:: 3\n\n- [x] L1 · [[ABCD1003"
    assert progress.PAGE.read_text("utf-8") == PAGE.replace(before, after)   # the other unit is untouched
    r = progress.read()
    assert r["ABCD1003"] == {"covered": {"L1", "L2"}, "listed": {"L1", "L2", "L10"}, "practice": 1, "mocks": 3}
    assert grade_practice.bump(dict(u, code="ABCD9999"), "mocks") is False


def test_dashboards_and_weak_points_read_front_matter(unit_cfg, sandbox):
    u = unit_cfg
    rc = common.unit_path(u, "recall_checks")
    pc = common.unit_path(u, "practice_checks")
    rc.mkdir(parents=True)
    pc.mkdir(parents=True)
    (rc / "recall_L3.md").write_text("---\nunit: ABCD1003\ntype: recall check\nlecture: L3\nsource: recall-check\n"
                                     "attempt_date: 2099-11-15\nscore: 62% (5/8)\ntally: 4/2/1/0/1\n---\n# Check\n\n"
                                     "## Misconceptions to fix\n- poles vs zeros\n", "utf-8")
    (pc / "mock_1.md").write_text("---\nunit: ABCD1003\ntype: practice check\nreference: mock exam 1\n"
                                  "attempt_date: 2099-11-14\nmarks: 31/60 (52%)\ntime: 118 min\n---\n# Check\n\n"
                                  "## Habits to fix\n- skipped the sketch\n", "utf-8")
    (sandbox["vault"] / "00_dashboard").mkdir()
    grade_recall.dashboard()
    grade_practice.dashboard()
    recall_dash = (sandbox["vault"] / "00_dashboard" / "recall_checks.md").read_text(U)
    practice_dash = (sandbox["vault"] / "00_dashboard" / "practice_checks.md").read_text(U)
    assert ("| ABCD1003 | L3 | 2099-11-15 | 62% (5/8) | 4/2/1/0/1 | "
            "[[units/2099_sc2_abcd1003/recall_checks/recall_L3|recall_L3]] |") in recall_dash
    assert ("| ABCD1003 | mock exam 1 | 2099-11-14 | 31/60 (52%) | 118 min | "
            "[[units/2099_sc2_abcd1003/practice_checks/mock_1|mock_1]] |") in practice_dash
    gaps = ("\n\nKnowledge gaps per lecture (put more of the paper on gap, shaky and untested lectures; solid ones "
            "still get their share of the scope):\n- L3: shaky (recall 62%, practice -, 0 error-log line(s))")
    assert g.weak_points(u) == ("Scores, weakest first:\n- practice: mock exam 1 31/60 (52%)\n"
                                "- recall check: L3 62% (5/8)" + gaps + "\n\nHabits and misconceptions from marked "
                                "attempts:\n- skipped the sketch (mock_1)\n- poles vs zeros (recall_L3)")
