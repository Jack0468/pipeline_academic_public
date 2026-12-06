"""gemini.py helpers that need no AI: context file names for agy, and salvaging answers agy wrote to a file.

Ported from the scratch suite (test_fixes, test_salvage).
"""
from __future__ import annotations

from urllib.parse import quote

from pipeline_academic import gemini


def test_context_names_are_readable_and_unique():
    taken: set[str] = set()
    names = [gemini.context_name(t, taken) for t in [
        "HANDWRITTEN (the student's own notes, rank 1): handwritten_ABCD1001_Lecture.md\n\nbody",
        "UNIT OUTLINE (official, sydney.edu.au): learning outcomes",
        "CANVAS (official course site): the lecturer's",
        "STUDENT'S OWN SUBMITTED WORK (typed answer sheets...",
        "ALREADY PRACTISED (exam-style problems...",
        "WEAK POINTS (the student's own record...",
        "QUESTIONS (the mock exam paper):\n\n## Question 1",
        "SOLUTIONS TO CHECK:\n\n## Question 1",
        "RECALL FILE for L3:\n\n...",
        "REFERENCE (L1 exam-style problems):\n\n",
        "lowercase start, no label",
        "WEAK POINTS (again)",
    ]]
    assert names[0] == "handwritten_ABCD1001_Lecture.md"
    assert names[1] == "unit_outline.md"
    assert names[-2] == "context.md"
    assert names[-1] == "weak_points_2.md"
    assert len(set(names)) == len(names)


def _uri(p) -> str:
    return "file:///" + quote(str(p).replace("\\", "/"), safe="/:")


def test_a_linked_artifact_replaces_a_summary_only_reply(tmp_path):
    art = tmp_path / "My Solutions.md"
    art.write_text("## Question 21\nfull worked answer\n" * 200, "utf-8")
    reply = f"A complete set of solutions has been saved to **[My Solutions.md]({_uri(art)})**. Summary: W = 36.52 mm."
    out = gemini.salvage_artifacts(reply)
    assert out.startswith("## Question 21") and len(out) > len(reply)
    gone = reply.replace("My%20Solutions", "Missing")
    assert gemini.salvage_artifacts(gone) == gone                  # a link to a missing file changes nothing


def test_plain_replies_and_small_linked_files_are_left_alone(tmp_path):
    assert gemini.salvage_artifacts("plain reply with no links") == "plain reply with no links"
    small = tmp_path / "tiny.md"
    small.write_text("x", "utf-8")
    real = "Long real answer " * 50 + f"(see [tiny]({_uri(small)}))"
    assert gemini.salvage_artifacts(real) == real
