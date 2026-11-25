"""The AI layer (REFACTOR_PLAN R3): validated replies, one retry with the problems named, backends. No AI calls."""
from __future__ import annotations

from pathlib import Path

import pytest

from pipeline_academic import gemini
from pipeline_academic.ai import backend, schema, tasks

REPLIES = Path(__file__).parent / "fixtures" / "replies"
GOOD = (REPLIES / "grade_recall_good.md").read_text("utf-8")
MALFORMED = (REPLIES / "grade_recall_malformed.md").read_text("utf-8")
CUT_OFF = (REPLIES / "grade_recall_cutoff.md").read_text("utf-8")

PRACTICE_GOOD = ("# Marking\n\n| Part | Marks |\n|---|---|\n| 1a | 2/2 |\n\n```json\n"
                 '{"awarded": 6.5, "available": 10, "allocated_min": 20, "used_min": null, "parts": ['
                 '{"id": "1a", "max": 2, "awarded": 2, "verdict": "correct", "fix": ""},'
                 '{"id": "1b", "max": 8, "awarded": 4.5, "verdict": "partial", "fix": "units"}],'
                 ' "habits": ["no sketch"], "requests": [], "questions": []}\n```\n')


# --- schema ------------------------------------------------------------------------------------------------------

def test_schema_messages_name_the_problem():
    sch = schema.load("recall_check")
    assert schema.errors({"total": 3, "correct": 1, "partial": 1, "wrong": 0, "items": []}, sch) == []
    errs = schema.errors({"total": "3", "correct": 1, "partial": 1,
                          "items": [{"n": 1, "verdict": "maybe"}, {"verdict": "correct"}]}, sch)
    assert "reply: missing 'wrong'" in errs
    assert "reply.total: expected integer, got str" in errs
    assert any("reply.items[0].verdict: 'maybe' is not one of" in e for e in errs)
    assert "reply.items[1]: missing 'n'" in errs
    assert schema.errors(True, {"type": "integer"}) == ["reply: expected integer, got bool"]


# --- each converted task: good, malformed, cut off ---------------------------------------------------------------

def test_recall_check_good_reply():
    md, data = tasks.RECALL_CHECK.check(GOOD)
    assert md.startswith("# Recall check") and data["total"] == 3


@pytest.mark.parametrize("reply, problem", [(MALFORMED, "does not parse"), (CUT_OFF, "no ```json summary")])
def test_recall_check_bad_replies_are_errors(reply, problem):
    with pytest.raises(tasks.MalformedReply) as e:
        tasks.RECALL_CHECK.check(reply)
    assert problem in str(e.value) and e.value.reply == reply


def test_recall_check_summary_that_breaks_the_schema():
    bad = GOOD.replace('"verdict": "partial"', '"verdict": "half right"')
    with pytest.raises(tasks.MalformedReply, match="half right"):
        tasks.RECALL_CHECK.check(bad)


def test_practice_check_good_malformed_and_cut_off():
    md, d = tasks.PRACTICE_CHECK.check(PRACTICE_GOOD)
    assert d["awarded"] == 6.5 and md.endswith("| 1a | 2/2 |")
    with pytest.raises(tasks.MalformedReply, match="missing 'available'"):
        tasks.PRACTICE_CHECK.check(PRACTICE_GOOD.replace('"available": 10, ', ""))
    with pytest.raises(tasks.MalformedReply, match="no ```json"):
        tasks.PRACTICE_CHECK.check(PRACTICE_GOOD[:PRACTICE_GOOD.index('"parts"')])


SOLUTIONS = "## Question 1\nA because x\n\n## Question 2\nB because y\n"


def test_solution_check_needs_every_question_back():
    assert tasks.SOLUTION_CHECK.check("\n# Solutions\n" + SOLUTIONS, SOLUTIONS).startswith("# Solutions")
    with pytest.raises(tasks.MalformedReply, match="missing Q2"):
        tasks.SOLUTION_CHECK.check("# Solutions\n## Question 1\nA\n", SOLUTIONS)          # cut off
    with pytest.raises(tasks.MalformedReply, match="does not start"):
        tasks.SOLUTION_CHECK.check("Here are the checked solutions:\n" + SOLUTIONS, SOLUTIONS)


# --- run: one retry that names the problems ------------------------------------------------------------------

def test_run_retries_once_with_the_problems_then_succeeds():
    fake = backend.FakeBackend([CUT_OFF, GOOD])
    log = tasks.Attempts()
    md, data = tasks.run(tasks.RECALL_CHECK, fake.generate, ["a.pdf"], "Mark this.", texts=["ctx"], attempts=log)
    assert data["total"] == 3 and len(fake.calls) == 2
    assert "YOUR PREVIOUS REPLY COULD NOT BE USED: no ```json summary" in fake.calls[1][1]
    assert fake.calls[1][2] == ["ctx"] and log.rejected == [["no ```json summary block at the end (cut off?)"]]


def test_run_raises_after_two_bad_replies_and_keeps_the_last():
    fake = backend.FakeBackend([CUT_OFF, MALFORMED])
    with pytest.raises(tasks.MalformedReply) as e:
        tasks.run(tasks.RECALL_CHECK, fake.generate, [], "Mark this.")
    assert e.value.reply == MALFORMED and len(fake.calls) == 2


def test_a_good_first_reply_costs_one_call():
    fake = backend.FakeBackend([GOOD])
    tasks.run(tasks.RECALL_CHECK, fake.generate, [], "Mark this.")
    assert len(fake.calls) == 1


# --- backends and retries ----------------------------------------------------------------------------------------

def test_handoff_writes_a_bundle_then_reads_the_pasted_reply(tmp_path):
    pdf = tmp_path / "attempt.pdf"
    pdf.write_bytes(b"%PDF x")
    h = backend.HandoffBackend(tmp_path / "handoff")
    with pytest.raises(backend.HandoffPending) as e:
        tasks.run(tasks.RECALL_CHECK, h.generate, [pdf], "Mark this.", texts=["RECALL FILE"])
    d = e.value.folder
    assert (d / "prompt.md").read_text("utf-8") == "Mark this."
    assert (d / "files" / "attempt.pdf").exists() and (d / "context_1.md").read_text("utf-8") == "RECALL FILE"
    assert "reply.md" in (d / "README.md").read_text("utf-8")
    (d / "reply.md").write_text(GOOD, "utf-8")
    md, data = tasks.run(tasks.RECALL_CHECK, h.generate, [pdf], "Mark this.", texts=["RECALL FILE"])
    assert data["total"] == 3                       # validated like any other reply


def test_with_retries_never_retries_quota_or_a_handoff(tmp_path):
    calls = []

    def fails(exc):
        def f():
            calls.append(exc)
            raise exc
        return f

    for exc in (gemini.DailyQuotaExhausted(None), backend.HandoffPending(tmp_path)):
        calls.clear()
        with pytest.raises(type(exc)):
            backend.with_retries(fails(exc), wait_s=0, log=lambda m: None)
        assert len(calls) == 1
    calls.clear()
    with pytest.raises(RuntimeError):
        backend.with_retries(fails(RuntimeError("agy timed out")), tries=3, wait_s=0, log=lambda m: None)
    assert len(calls) == 3


def test_retrying_keeps_the_call_signature():
    seen = []
    wrapped = backend.retrying(lambda pdfs, prompt, texts=None, **kw: seen.append((pdfs, prompt, texts, kw)) or "ok",
                               wait_s=0)
    assert wrapped([], "p", texts=["t"], temperature=0.1) == "ok" and seen == [([], "p", ["t"], {"temperature": 0.1})]
