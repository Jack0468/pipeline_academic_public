"""The run log (REFACTOR_PLAN R5): set up by a command's entry point, silent for a library import, one line per AI
call with sizes and timings but never the prompt or the reply."""
from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path

import pytest

from pipeline_academic import gemini, runlog

PKG = Path(__file__).parents[1] / "src"


@pytest.fixture
def run_log(sandbox, monkeypatch):
    """runlog.setup() into the sandbox's state/logs, undone afterwards."""
    root = logging.getLogger(runlog.ROOT)
    before = list(root.handlers)
    monkeypatch.setattr(runlog, "_done", False)
    runlog.setup(level="critical")
    yield sandbox["state"] / "logs" / "pipeline.log"
    for h in root.handlers[len(before):]:
        h.close()
    root.handlers[:] = before
    root.propagate = True


def test_importing_the_package_sets_up_no_log(tmp_path):
    code = ("import logging, pipeline_academic.gemini, pipeline_academic.ai.tasks; "
            "print([type(h).__name__ for h in logging.getLogger('pipeline_academic').handlers])")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=tmp_path,
                         env=dict(os.environ, PYTHONPATH=str(PKG)))
    assert out.stdout.strip() == "['NullHandler']", out.stderr


def test_an_ai_call_is_one_line_without_the_prompt_or_reply(run_log, monkeypatch, tmp_path):
    monkeypatch.setattr(gemini, "BACKEND", "command")
    monkeypatch.setattr(gemini, "_generate", lambda *a: "THE SECRET REPLY")
    monkeypatch.setattr(gemini, "generate", REAL_GENERATE)
    pdf = tmp_path / "a.pdf"
    assert gemini.generate([pdf], "THE SECRET PROMPT", texts=["ctx"]) == "THE SECRET REPLY"
    text = run_log.read_text("utf-8")
    assert "command call by" in text and "1 PDF(s), 1 text block(s), prompt 17 chars" in text
    assert "reply 16 chars" in text
    assert "SECRET" not in text


def test_a_failed_call_is_logged_and_still_raised(run_log, monkeypatch):
    def boom(*a):
        raise RuntimeError("agent crashed")
    monkeypatch.setattr(gemini, "_generate", boom)
    monkeypatch.setattr(gemini, "generate", REAL_GENERATE)
    with pytest.raises(RuntimeError):
        gemini.generate([], "p")
    assert "RuntimeError: agent crashed" in run_log.read_text("utf-8")


def test_a_rejected_reply_is_logged(run_log):
    from pipeline_academic.ai import tasks

    def parse(reply, context):
        if reply == "bad":
            raise tasks.MalformedReply("demo", ["no summary block"], reply)
        return reply
    replies = iter(["bad", "good"])
    assert tasks.run(tasks.Task("demo", parse), lambda *a, **k: next(replies), [], "p") == "good"
    assert "demo: reply rejected (no summary block); asking once more" in run_log.read_text("utf-8")


REAL_GENERATE = gemini.generate          # conftest replaces gemini.generate per test; this is the module's own
