"""The command backend (any agent CLI) and the hand-off backend, with a fake agent program. No real AI."""
from __future__ import annotations

import sys

import pytest

from pipeline_academic import gemini
from pipeline_academic.ai import agents, backend

FAKE = '''import pathlib, sys
task = pathlib.Path("TASK.md").read_text("utf-8")
files = sorted(p.name for p in pathlib.Path(".").iterdir() if p.name != "TASK.md")
mode = task.splitlines()[0]
if mode == "QUOTA":
    print("Error: usage limit reached"); sys.exit(1)
if mode == "SILENT":
    sys.exit(0)
print("# Answer"); print("task: " + mode); print("files: " + ", ".join(files)); print("arg: " + sys.argv[-1][:20])
'''


@pytest.fixture
def agent(tmp_path, monkeypatch):
    script = tmp_path / "fake_agent.py"
    script.write_text(FAKE, "utf-8")
    monkeypatch.setenv("AI_COMMAND", f'"{sys.executable}" "{script}"')
    return tmp_path


def test_split_command_keeps_quoted_paths():
    assert agents.split_command('"C:/Program Files/x/agent.exe" -p --flag "a b"') == [
        "C:/Program Files/x/agent.exe", "-p", "--flag", "a b"]


def test_the_agent_gets_copies_and_answers(agent):
    pdf = agent / "Lecture 1.pdf"
    pdf.write_bytes(b"%PDF fake")
    out, name = agents.run([pdf], ["RECALL FILE for L1:\n\nprompts"], "Mark this attempt.")
    assert out.splitlines()[0] == "# Answer" and "task: Mark this attempt." in out
    assert "00_Lecture_1.pdf" in out and ".md" in out                     # the PDF and the text block, as copies
    assert "arg: Your task is in the" in out and name == "python"
    assert pdf.read_bytes() == b"%PDF fake"                               # the original is untouched


def test_quota_and_empty_answers(agent):
    with pytest.raises(gemini.DailyQuotaExhausted):
        agents.run([], [], "QUOTA")
    with pytest.raises(RuntimeError, match="no answer"):
        agents.run([], [], "SILENT")


def test_presets_and_a_missing_program(monkeypatch):
    monkeypatch.delenv("AI_COMMAND", raising=False)
    monkeypatch.setenv("AI_AGENT", "codex")
    assert agents.command() == ("codex", agents.PRESETS["codex"])
    monkeypatch.setenv("AI_AGENT", "nope")
    with pytest.raises(RuntimeError, match="no preset"):
        agents.command()
    monkeypatch.setenv("AI_COMMAND", "definitely-not-installed-agent -p")
    with pytest.raises(RuntimeError, match="not found"):
        agents.run([], [], "x")


def test_handoff_stops_like_a_quota_stop_then_reads_the_reply(sandbox, monkeypatch):
    monkeypatch.undo()                                   # the real gemini.generate (no network: hand-off only)
    monkeypatch.setattr(gemini, "BACKEND", "handoff")
    with pytest.raises(gemini.DailyQuotaExhausted) as e:
        gemini.generate([], "Write recall questions.", texts=["slides text"])
    assert isinstance(e.value, backend.HandoffPending)
    (e.value.folder / "reply.md").write_text("```markdown\n## Recall prompts\n1. x\n```", "utf-8")
    assert gemini.generate([], "Write recall questions.", texts=["slides text"]) == "## Recall prompts\n1. x"
    assert gemini.used_model() == "handoff"
