"""Checks on mock papers and model replies: givens, answer leaks, the solutions separator, handbook guards.

Ported from the scratch suite (test_givens, test_leaks, test_split, test_handbook_guards).
"""
from __future__ import annotations

import pytest

from pipeline_academic import book_index
from pipeline_academic import build_handbook as b
from pipeline_academic import gen_practice_exam as g
from pipeline_academic import mock_writer as mw

# --- givens that hand over a conversion the question asks for -------------------------------------------------

FLAGGED = {
    "f with its lambda": r"operates at $f = 10.0\text{ GHz}$ ($\lambda = 0.030\text{ m}$)",
    "'wavelength of' form": r"at 2.45 GHz, with wavelength of 12.2 cm",
    "f with omega": r"$f = 300\,\text{MHz}$ and $\omega = 1.885 \times 10^9$ rad/s",
    "lambda with beta": r"$\lambda = 0.5\text{ m}$, $\beta = 12.57$ rad/m",
    "W with dBm": r"$P_t = 10.0\text{ W}$ ($+40.0\text{ dBm}$)",
    "dB with linear": r"$D = 9.00\text{ dBi}$ (7.94)",
    "guided and free-space lambda with f": r"in a substrate $\varepsilon_r = 4$ at 5 GHz the guided wavelength "
                                           r"$\lambda_g$ ... with $\lambda = 3.0\text{ cm}$",
}
PASSED = {
    "unrelated lambda and f": r"a 1550 nm laser ($\lambda = 1550\text{ nm}$) modulated at 10 GHz",
    "f with c and relative sizes": r"at $f = 2.50\text{ GHz}$ ($c = 3.00 \times 10^8\text{ m/s}$), spacing "
                                   r"$d = 0.40\lambda$, length $l = \lambda/8$",
    "fallback line": "operates at 10.0 GHz.\n*(If you could not find lambda in (a), use $\\lambda = 0.030$ m.)*",
}


@pytest.mark.parametrize("text", FLAGGED.values(), ids=FLAGGED.keys())
def test_conversion_given_is_flagged(text):
    assert mw.conversion_issue(text) is not None


@pytest.mark.parametrize("text", PASSED.values(), ids=PASSED.keys())
def test_conversion_given_passes(text):
    assert mw.conversion_issue(text) is None


def test_multiple_choice_options_with_values_are_not_flagged():
    mc = {1: "## Question 1 (1 mark)\nWhat is the wavelength at 10 GHz?\nA. $\\lambda = 0.030$ m\n"
             "B. $\\lambda = 0.30$ m\nC. x\nD. y"}
    assert mw.given_issues(mc, "mc") == {}


# --- answer leaks in a multiple-choice paper ---------------------------------------------------------------------

KEY = "DDABDBACADBACACBDCCB"


def test_strip_answer_leaks_removes_leak_lines_only():
    paper = ("## Question 1 (1 marks, 2 min)\nSelect the correct option for the far-field condition.\nA. one\nB. two\n"
             "**Correct Answer: B**\nC. three\nD. four\nAnswer: (C)\nOption: D\nmc_key: DDAB\n=====SOLUTIONS=====\n"
             "Which answer key concept applies here?\nThe answer is in the stem: it depends on r.\n")
    out, n = g.strip_answer_leaks(paper, KEY)
    assert n == 5
    for kept in ("Select the correct option", "Which answer key concept", "The answer is in the stem"):
        assert kept in out


def test_a_line_holding_the_drawn_key_is_removed():
    out, n = g.strip_answer_leaks("## Question 3\nkey DDABDBACADBACACBDCCB here\nA. x\n", KEY)
    assert n == 1 and "DDAB" not in out


def test_a_clean_paper_loses_nothing(mock_md):
    body = mock_md[0].split("---", 2)[2]
    assert g.strip_answer_leaks(body, KEY) == (body, 0)


# --- splitting a reply into questions and solutions --------------------------------------------------------------

SEPARATORS = {
    "exact": "## Question 1\nq\n=====SOLUTIONS=====\n## Question 1\ns",
    "spaced": "## Question 1\nq\n===== SOLUTIONS =====\n## Question 1\ns",
    "bold": "## Question 1\nq\n**=====SOLUTIONS=====**\n## Question 1\ns",
    "heading": "## Question 1\nq\n\n# Solutions\n\n## Question 1\ns",
    "worked heading": "## Question 1\nq\n## Worked solutions\n## Question 1\ns",
}


@pytest.mark.parametrize("reply", SEPARATORS.values(), ids=SEPARATORS.keys())
def test_split_reply_accepts_separator_variants(reply):
    q, s = mw.split_reply(reply)
    assert q.endswith("q") and s.startswith("## Question 1") and "s" in s


def test_split_reply_without_a_separator_raises():
    with pytest.raises(ValueError):          # a sentence containing 'solutions' is not a separator
        mw.split_reply("## Question 1\nno separator; the word solutions inside a sentence")


# --- per-lecture cap -------------------------------------------------------------------------------------------

def test_lecture_cap_follows_the_question_count():
    assert mw.lecture_cap([{"kind": "written", "count": 3, "marks": 30}]) == pytest.approx(1 / 3)
    assert mw.lecture_cap([{"kind": "mc", "count": 20, "marks": 20},
                           {"kind": "written", "count": 6, "marks": 40}]) == 0.20
    assert mw.lecture_cap([{"kind": "written", "count": None, "marks": 100}]) == 0.20


# --- handbook guards -----------------------------------------------------------------------------------------

def test_own_traps_must_name_their_source():
    md = ("**Trap (you):** Forgot the end-around carry. [error log 2026-11-18]\n"
          "**Trap (you):** Used bytes for the offset.\n"
          "**Trap (you):** None logged.\n"
          "**Trap (you):** Missed the -2 hosts. [recall check L5]\n"
          "**Trap:** generic one")
    out, n = b.check_own_traps(md)
    assert n == 2
    assert "**Trap (you):** Forgot the end-around carry. [error log 2026-11-18]" in out
    assert "**Trap (you):** Missed the -2 hosts. [recall check L5]" in out
    assert "**Trap:** Used bytes for the offset." in out
    assert "None logged" not in out


HIDDEN = ("# T\n\n## 1. Checksum (L7)\n**Use when:** checksum\n\n## Concepts\n| a | b |\n\n## Index phrases\n"
          "| Asked for | Go to |\n|---|---|\n| receiver accepts or discards | 1. Checksum (L7) |\n")


def test_index_phrases_do_not_print_but_keep_line_numbers():
    printed = b.drop_worklists(HIDDEN, b.PHRASES)
    assert printed.count("\n") == HIDDEN.count("\n") and "accepts or discards" not in printed
    assert "receiver accepts or discards" in b.drop_worklists(HIDDEN)
    assert b.PHRASES.match("## Lookup") is not None          # older handbooks' Lookup counts as index phrases


def test_the_index_reads_hidden_phrases_even_on_the_last_line():
    lines = HIDDEN.splitlines()
    ix = book_index.build(lines, {i: 1 for i in range(len(lines))}, {}, {})
    assert any("accepts or discards" in k.lower() for k in ix.e)
