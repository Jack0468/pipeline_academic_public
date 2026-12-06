"""vault/: the one home of each vault format (REFACTOR_PLAN R2). Pure text in, text out."""
from __future__ import annotations

import pytest

from pipeline_academic.vault import ledger, markdown, paper, progress, recall

BODY = "# T\n\n## Summary\nline\n\n## Facts\nf\n"
NOTE = "---\nunit: ABCD1003\ntype: recall\nauthors:\n  - me\nslides: \"file:///x.pdf\"\n---\n" + BODY


# --- markdown ---------------------------------------------------------------------------------------------------

def test_front_matter_scalars_only():
    assert markdown.front_matter(NOTE) == {"unit": "ABCD1003", "type": "recall", "slides": '"file:///x.pdf"'}
    assert markdown.front_matter("# no front matter\n") == {}
    assert markdown.front_matter(NOTE.replace("\n", "\r\n"))["type"] == "recall"      # text read as bytes


def test_strip_and_split_front():
    assert markdown.strip_front(NOTE).startswith("# T")
    head, body = markdown.split_front(NOTE)
    assert head + body == NOTE and head.endswith("---\n") and body.startswith("# T")
    assert markdown.split_front("# T\n") == ("", "# T\n")


def test_sections():
    assert markdown.section(NOTE, "Summary") == "line"
    assert markdown.section(NOTE, "Facts") == "f"
    assert markdown.section(NOTE, "Missing") == ""
    s, e = markdown.section_span(NOTE, "Summary")
    assert NOTE[s:e] == "line\n\n"
    assert "## Facts" not in markdown.drop_sections(NOTE, "Facts|Other") and "## Summary" in NOTE


def test_property_edits():
    assert markdown.add_property("# T\n", "mock_uid", "ab12") == "---\nmock_uid: ab12\n---\n# T\n"
    assert markdown.add_property(NOTE, "k", "v").startswith("---\nk: v\nunit:")
    assert "type: check\n" in markdown.set_property(NOTE, "type", "check")
    assert markdown.keep_properties(NOTE, {"unit"}) == "---\nunit: ABCD1003\n---\n" + BODY


# --- ledger -----------------------------------------------------------------------------------------------------

def test_append_once_adds_a_heading_once_and_skips_known_keys():
    text, n = ledger.append_once("# Log\n", [("k:1", "- one <!-- k:1 -->")], "## From checks")
    assert (text, n) == ("# Log\n\n## From checks\n\n- one <!-- k:1 -->\n", 1)
    again, n2 = ledger.append_once(text, [("k:1", "- one <!-- k:1 -->"), ("k:2", "- two <!-- k:2 -->")],
                                   "## From checks")
    assert n2 == 1 and again.count("## From checks") == 1 and again.endswith("- one <!-- k:1 -->\n- two <!-- k:2 -->\n")
    assert ledger.append_once(again, [("k:2", "x")], "## From checks") == (None, 0)


def test_append_once_replace_keeps_ticks_when_asked():
    text = "# S\n\n## To add\n\n- [x] a <!-- r:s:1 -->\n- [ ] b <!-- r:s:2 -->\n"
    out, n = ledger.append_once(text, [("r:s:2", "- [ ] b2 <!-- r:s:2 -->")], "## To add", replace="<!-- r:s:",
                                keep_ticked=True)
    assert n == 1 and "- [x] a" in out and "- [ ] b <!--" not in out and "b2" in out


# --- progress ---------------------------------------------------------------------------------------------------

PAGE = "# P\n\n## ABCD1001 · exam x\nmocks_done:: 0\n- [ ] L1 · [[ABCD1001_L1|recall]]\n\n## ABCD1003 · exam y\n" \
       "practice_blocks_done:: 2\n- [ ] L1 · [[ABCD1003_L1|recall]]\n"


def test_progress_edits_touch_one_unit():
    ticked = progress.tick(PAGE, "ABCD1003", "L1")
    assert ticked.count("[x]") == 1 and "- [x] L1 · [[ABCD1003" in ticked
    assert progress.tick(ticked, "ABCD1003", "L1") is None and progress.tick(PAGE, "ABCD9999", "L1") is None
    assert "practice_blocks_done:: 3" in progress.bump(PAGE, "ABCD1003", "practice")
    assert progress.bump(PAGE, "ABCD1003", "mocks") is None                  # this unit has no mocks counter
    added = progress.add_lectures(PAGE, "ABCD1001", ["L2", "L3"])
    new_lines = "- [ ] L2 · [[ABCD1001_L2|recall]]\n- [ ] L3 · [[ABCD1001_L3|recall]]\n"
    assert added == PAGE.replace("[[ABCD1001_L1|recall]]\n\n", "[[ABCD1001_L1|recall]]\n" + new_lines + "\n")
    assert progress.read(added)["ABCD1001"]["listed"] == {"L1", "L2", "L3"}


# --- paper ------------------------------------------------------------------------------------------------------

PAPER = ("# Section A: Multiple choice (2 marks)\nintro\n## Question 1 (1 mark)\nstem one\nA. x\nB. y\n"
         "## Question 2 (1 mark)\nstem two\n# Section B: Extended answer (8 marks)\n## Question 3 (8 marks)\n"
         "(a) part [3 marks]\n(b) part [5 marks]\n")


def test_the_two_block_rules():
    blocks = paper.question_blocks(PAPER)
    assert sorted(blocks) == [1, 2, 3] and "# Section B" not in blocks[2]          # a section heading ends Q2
    runs = paper.question_runs(PAPER)
    assert "# Section B" in runs["2"] and not runs["2"].startswith("## Question")  # Q2 runs on to Q3
    with_head = paper.question_runs_with_heading(PAPER)
    assert with_head[2].startswith("## Question 2") and "# Section B" in with_head[2]


def test_sections_headings_and_times():
    assert paper.section_heading(PAPER) == "# Section A: Multiple choice (2 marks)\nintro"
    assert paper.section_text(PAPER, "B").startswith("# Section B") and paper.section_text(PAPER, "C") is None
    timed = paper.set_heading_times(PAPER, lambda marks: f"{2 * marks:g}")
    assert "## Question 3 (8 marks, 16 min)" in timed
    assert paper.set_heading_times(timed, lambda marks: f"{3 * marks:g}").count("(8 marks, 24 min)") == 1
    old = "## Question 1 (2 marks · " + paper.SW + " 4 min)\n"
    assert paper.set_heading_times(old, lambda m: "6") == "## Question 1 (2 marks, 6 min)\n"
    assert paper.without_heading("## Question 1 (1 mark)\nbody") == "body"


def test_split_reply_falls_back_to_a_separator_inside_a_line():
    assert paper.split_reply("q text  =====SOLUTIONS===== s text") == ("q text", "s text")
    with pytest.raises(ValueError):
        paper.split_reply("no separator")


def test_parts_of_a_written_question():
    parts, warnings = paper.parse_paper(PAPER)
    assert [(p.question, p.part, p.marks, p.multiple_choice) for p in parts] == [
        (1, "", 1, True), (2, "", 1, False), (3, "a", 3, False), (3, "b", 5, False)]
    assert not warnings


# --- recall -----------------------------------------------------------------------------------------------------

def test_exam_style_problems():
    md = ("# L3\n## Recall prompts\n1. not this\n## Exam-style problems\n1. First [2 marks]\n"
          "**Problem total: 2 marks**\n2. Second (a) x [3 marks]\n> [!answer]- Answers\n> 1. y\n## Common traps\n- z\n")
    assert recall.problems(md) == [("1", "First [2 marks]\n"), ("2", "Second (a) x [3 marks]\n")]
    assert recall.exam_style(md).startswith("## Exam-style problems") and "Common traps" not in recall.exam_style(md)
    assert recall.problems("# no section\n") == []
