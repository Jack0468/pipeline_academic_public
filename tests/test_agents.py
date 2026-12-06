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


def test_the_claude_preset_ends_its_options_before_the_instruction(monkeypatch):
    """--allowedTools takes several values; without "--" the instruction became a tool name (live trial, 2026-12-02)."""
    monkeypatch.delenv("AI_COMMAND", raising=False)
    monkeypatch.setenv("AI_AGENT", "claude")
    for search in (False, True):
        _, cmd = agents.command(search)
        assert cmd[-1] == "--" and "--allowedTools" in cmd
    assert "WebSearch" in agents.command(True)[1] and "WebSearch" not in agents.command(False)[1]


def test_a_missing_agent_is_not_retried(monkeypatch):
    monkeypatch.setenv("AI_COMMAND", "definitely-not-installed-agent -p")
    calls = []

    def run():
        calls.append(1)
        return agents.run([], [], "x")
    with pytest.raises(agents.AgentMissing):
        backend.with_retries(run, wait_s=0, log=lambda m: None)
    assert len(calls) == 1


def test_a_hand_off_is_keyed_on_file_content_and_keeps_same_named_files_apart(tmp_path):
    """Engineering review 2026-12-02: a replaced lecture of the same name reused the old reply; two inputs with the
    same name overwrote each other in files/."""
    h = backend.HandoffBackend(tmp_path / "handoff")
    a, b = tmp_path / "u1" / "slides.pdf", tmp_path / "u2" / "slides.pdf"
    for p, text in ((a, "first"), (b, "second")):
        p.parent.mkdir()
        p.write_text(text, "utf-8")
    with pytest.raises(backend.HandoffPending) as e:
        h.generate([a, b], "Check this.")
    d = e.value.folder
    assert sorted(x.name for x in (d / "files").iterdir()) == ["slides.pdf", "slides_2.pdf"]
    (d / "reply.md").write_text("the answer", "utf-8")
    assert h.generate([a, b], "Check this.") == "the answer"
    a.write_text("a new version of the lecture", "utf-8")            # same name, new content
    with pytest.raises(backend.HandoffPending) as e2:
        h.generate([a, b], "Check this.")
    assert e2.value.folder != d


@pytest.mark.parametrize("message, kind", [
    ("Error: usage limit reached", "daily"),                                             # the fake agent's QUOTA
    ("Claude AI usage limit reached|1764700000", "daily"),
    ("You've hit your usage limit. Upgrade or try again later", "daily"),
    ("429 RESOURCE_EXHAUSTED: Quota exceeded for metric GenerateRequestsPerDay", "daily"),
    ("Quota exceeded for quota metric 'Requests per minute'", "throttle"),
    ("429 Too Many Requests", "throttle"),
    ("rate limit exceeded, retry after 20s", "throttle"),
    ("The model is overloaded. Please try again later.", "throttle"),
    ("RESOURCE_EXHAUSTED", "daily"),                                                     # unexplained: stop safely
    ("exit 1: file not found", ""),
    ("processed 429 lines", ""),                                                         # a number, not an HTTP 429
])
def test_a_limit_message_is_daily_or_a_short_throttle(message, kind):
    """Review 2026-12-02: any 429 or 'rate limit' stopped the whole batch as if the day's quota were gone."""
    assert gemini.limit_kind(message) == kind
