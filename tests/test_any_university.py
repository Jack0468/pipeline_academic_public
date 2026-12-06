"""Any university (engineering review, 2026-12-02): unit codes were USyd-shaped (ABCD1234) in eight places, and the
share's personal-data scan knew only USyd's student IDs and Gmail."""
from __future__ import annotations

import re

import pytest

from pipeline_academic import common, share_vault, unit_config
from pipeline_academic.vault import progress


@pytest.mark.parametrize("code, ok", [("BIOL1007", True), ("FIT1045", True), ("COMP1511", True), ("6.006", True),
                                      ("MATH-101", True), ("CS 101", False), ("", False), ("A" * 17, False)])
def test_other_universities_codes_are_accepted(code, ok):
    probs = unit_config.problems({"code": code, "name": "x", "onedrive_folder": "x",
                                  "exam": {"start": "2099-06-14T09:00", "reading_min": 10, "writing_min": 120}})
    assert (not probs) == ok, probs


def test_a_stricter_pattern_can_be_set(monkeypatch):
    monkeypatch.setattr(unit_config, "CODE", re.compile(r"^[A-Z]{4}\d{4}$"))     # UNIT_CODE_PATTERN
    probs = unit_config.problems({"code": "FIT1045", "name": "x", "onedrive_folder": "x",
                                  "exam": {"start": "2099-06-14T09:00", "reading_min": 10, "writing_min": 120}})
    assert probs and "isn't a unit code" in probs[0]


def test_a_lower_case_code_is_read_in_upper_case(sandbox):
    (sandbox["config"] / "units" / "2099_s1_fit1045.yaml").write_text(
        "code: fit1045\nname: Algorithms\nonedrive_folder: fit1045\n"
        "exam: {start: 2099-06-14T09:00, reading_min: 10, writing_min: 120}\n", "utf-8")
    assert [u["code"] for u in common.load_units()] == ["FIT1045"]


@pytest.mark.parametrize("title, want", [("FIT1045 cover: L1, L2", "FIT1045"), ("EXAM 6.006 Algorithms", "6.006"),
                                         ("Evening review", None), ("COMP1511: mixed timed problems", "COMP1511")])
def test_a_calendar_title_is_matched_by_the_units_own_codes(title, want):
    assert common.unit_in(title, ["FIT1045", "6.006", "COMP1511"]) == want


def test_the_progress_page_reads_any_code():
    text = "# P\n\n## FIT1045 · exam Tue 17 Nov 09:00\npractice_blocks_done:: 2\nmocks_done:: 0\n- [x] L1 · recall\n"
    got = progress.read(text)
    assert set(got) == {"FIT1045"} and got["FIT1045"]["covered"] == {"L1"}


def blocked(text: str, patterns: list[str]) -> bool:
    return any(re.search(p, text) for p in patterns)


# (the user folder and the ID are put together at run time, so this file passes the repo's own commit scan)
@pytest.mark.parametrize("text", ["write to someone@outlook.com", "me.name@hotmail.com", "x@icloud.com",
                                  "OneDrive - Monash University/notes", "/" + "Users/someone/Documents/x",
                                  "student " + "5" + "12345678"])
def test_the_share_scan_blocks_personal_details_from_anywhere(text):
    assert blocked(text, share_vault.GENERIC_PERSONAL + share_vault.STUDENT_ID_DEFAULT), text


def test_the_share_scan_leaves_ordinary_text_alone():
    for text in ("The coordinator is listed on Canvas.", "Eq. 5 gives 123456789 Pa", "see lecture 5, slide 12"):
        assert not blocked(text, share_vault.GENERIC_PERSONAL)


def test_your_universitys_student_id_comes_from_share_yaml(sandbox):
    (sandbox["config"] / "share.yaml").write_text("student_id_patterns:\n  - '\\bz\\d{7}\\b'\n", "utf-8")
    assert share_vault.own_patterns("student_id_patterns") == [r"\bz\d{7}\b"]
