"""Any AI agent CLI as the pipeline's backend (GEMINI_BACKEND=command), run the way agy is run.

Each call copies the PDFs and text blocks into a new temporary folder, writes the task to TASK.md there, runs the
agent in that folder with a one-line instruction to read TASK.md, and takes its standard output as the answer. The
agent can't touch your files: it only ever sees copies.

Choose the agent with AI_AGENT (a preset) or give the full command line in AI_COMMAND:

    AI_AGENT=claude    Claude Code:  claude -p --allowedTools Read   (reads PDFs itself)
    AI_AGENT=codex     Codex CLI:    codex exec --skip-git-repo-check --sandbox read-only
    AI_AGENT=gemini    Gemini CLI:   gemini -p
    AI_COMMAND=...     anything else; the instruction is added as the last argument

The presets are starting points: each agent's flags change between versions, so check `<agent> --help`, and try a
small task first (docs/USER_GUIDE.md, "Using a different AI"). AI_TIMEOUT_S sets the time limit (default 1200).
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from pipeline_academic import runlog

PRESETS = {
    # --allowedTools takes several values: "--" ends them, or the instruction would be read as a tool name and
    # claude -p would get no prompt (found in the live trial, 2026-12-02)
    "claude": ["claude", "-p", "--allowedTools", "Read", "--"],
    "codex": ["codex", "exec", "--skip-git-repo-check", "--sandbox", "read-only"],
    "gemini": ["gemini", "-p"],
}
INSTRUCTION = ("Your task is in the file TASK.md in the current folder. Read it and every input file it lists, then "
               "reply with only the output it asks for: no preamble, no questions, no files.")
RULES = """
---
How to run this task:
- The input files are in the current folder: {names}. Read every one completely (every page of every PDF).
- Do not create, edit or delete files and do not run commands. {search}
- Your final answer must be only the requested Markdown output, nothing before or after it.
"""


SEARCH_PRESETS = {      # the same agents when a task may search the web (search=True)
    "claude": ["claude", "-p", "--allowedTools", "Read", "WebSearch", "WebFetch", "--"],
}


class AgentMissing(RuntimeError):
    """The agent's program is not installed or AI_COMMAND is wrong: a setup problem, so it is never retried."""


def split_command(text: str) -> list[str]:
    """A command line into its parts; quotes group words (a Windows path with spaces) and are removed."""
    return [m.group(1) if m.group(1) is not None else m.group(2) for m in re.finditer(r'"([^"]*)"|(\S+)', text)]


def command(search: bool = False) -> tuple[str, list[str]]:
    """(name for the front matter, command line) from AI_COMMAND or AI_AGENT; with `search`, the preset that may
    search the web where the agent needs one."""
    custom = os.environ.get("AI_COMMAND", "").strip()
    if custom:
        cmd = split_command(custom)
        return Path(cmd[0]).stem, cmd
    agent = os.environ.get("AI_AGENT", "claude").strip().lower()
    if agent not in PRESETS:
        raise RuntimeError(f"AI_AGENT={agent!r} has no preset ({', '.join(PRESETS)}): set AI_COMMAND instead")
    return agent, list((SEARCH_PRESETS if search else PRESETS).get(agent, PRESETS[agent]))


def found() -> bool:
    """Is the agent's program on this machine?"""
    try:
        _, cmd = command()
    except RuntimeError:
        return False
    return bool(shutil.which(cmd[0]) or Path(cmd[0]).exists())


def run(pdfs: list[Path], texts: list[str], prompt: str, search: bool = False) -> tuple[str, str]:
    """-> (answer, agent name). Raises RuntimeError on a failed or empty run (with_retries retries those)."""
    from pipeline_academic.gemini import DailyQuotaExhausted, context_name, limit_kind
    name, cmd = command(search)
    exe = shutil.which(cmd[0]) or cmd[0]
    timeout = int(os.environ.get("AI_TIMEOUT_S", "1200"))
    # a timed-out agent can still hold a file open on Windows: cleaning up must not hide the real error
    with tempfile.TemporaryDirectory(prefix="agent_", ignore_cleanup_errors=True) as tmp:
        names = []
        for i, p in enumerate(pdfs):
            safe = re.sub(r"[^\w.-]+", "_", p.name)           # (no backslash inside an f-string: Python 3.10)
            dst = Path(tmp) / f"{i:02d}_{safe}"
            shutil.copyfile(p, dst)
            names.append(dst.name)
        taken = {"TASK.md"} | set(names)
        for t in texts:
            dst = Path(tmp) / context_name(t, taken)
            dst.write_text(t, "utf-8")
            names.append(dst.name)
        rules = RULES.format(names=", ".join(names) or "(none)",
                             search="You may search the web." if search else "Do not search the web.")
        (Path(tmp) / "TASK.md").write_text(prompt + "\n" + rules, "utf-8")
        runlog.get(__name__).debug("%s: running %s in a workspace of %d file(s), timeout %d s", name,
                                   Path(exe).name, len(names) + 1, timeout)
        try:
            r = subprocess.run([exe, *cmd[1:], INSTRUCTION], cwd=tmp, stdin=subprocess.DEVNULL, capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"{name} timed out after {timeout}s") from None
        except FileNotFoundError:
            raise AgentMissing(f"{name}: program {cmd[0]!r} not found (install it, or fix AI_COMMAND)") from None
    out = (r.stdout or "").strip()
    runlog.get(__name__).debug("%s: exit %d, %d chars on stdout, %d on stderr", name, r.returncode, len(out),
                               len(r.stderr or ""))
    if r.returncode != 0 or not out:
        msg = ((r.stdout or "") + " " + (r.stderr or ""))[-600:]
        kind = limit_kind(msg)
        if kind == "daily":
            raise DailyQuotaExhausted(None)
        if kind == "throttle":            # with_retries tries again after its wait
            raise RuntimeError(f"{name} is rate-limited for now (exit {r.returncode}): {msg.strip()[:200]}")
        raise RuntimeError(f"{name} failed (exit {r.returncode}): {msg.strip()[:300] or 'no answer'}")
    return out, name
