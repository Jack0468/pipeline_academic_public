"""Who answers an AI task (docs/REFACTOR_PLAN.md, R3).

    Backend          the protocol: generate(pdfs, prompt, texts=..., temperature=..., search=...) -> str, and model()
    GeminiBackend    agy (Google AI Pro) or the Gemini API, chosen by GEMINI_BACKEND; the calls live in gemini.py
    FakeBackend      scripted replies for tests; records every call
    HandoffBackend   for a model with no scripted access (ChatGPT Edu from 2027 S1): writes a ready-to-paste bundle
                     (prompt, context, the files to upload) and stops; `import_reply` reads the pasted answer back
    with_retries     the retry policy for transient failures (an agy timeout or crash); quota exhaustion and a
                     pending hand-off are never retried

A backend is passed in, never read from module state, so a test can hand any function a FakeBackend.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import time
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from pipeline_academic import runlog
from pipeline_academic.gemini import DailyQuotaExhausted


class Backend(Protocol):
    def generate(self, pdfs: list[Path], prompt: str, texts: list[str] | None = None, temperature: float = 0.3,
                 search: bool = False) -> str: ...

    def model(self) -> str: ...


class GeminiBackend:
    """agy or the Gemini API (GEMINI_BACKEND), through gemini.py."""

    def generate(self, pdfs, prompt, texts=None, temperature=0.3, search=False) -> str:
        from pipeline_academic import gemini
        return gemini.generate(pdfs, prompt, texts=texts, temperature=temperature, search=search)

    def model(self) -> str:
        from pipeline_academic import gemini
        return gemini.used_model()


class FakeBackend:
    """Replies from a list (or a function of the prompt), in order. `calls` records (pdfs, prompt, texts)."""

    def __init__(self, replies: list[str] | Callable[[str], str], name: str = "fake"):
        self.replies, self.name, self.calls = replies, name, []

    def generate(self, pdfs, prompt, texts=None, temperature=0.3, search=False) -> str:
        self.calls.append((list(pdfs), prompt, list(texts or [])))
        if callable(self.replies):
            return self.replies(prompt)
        if len(self.calls) > len(self.replies):
            raise AssertionError(f"FakeBackend: call {len(self.calls)} but only {len(self.replies)} replies")
        return self.replies[len(self.calls) - 1]

    def model(self) -> str:
        return self.name


class HandoffPending(DailyQuotaExhausted):
    """The task was written out for you to run elsewhere; nothing was answered yet. A kind of quota stop, so every
    command stops cleanly and resumes the same way ("run the same command again")."""

    def __init__(self, folder: Path):
        self.folder, self.retry_s = folder, None
        RuntimeError.__init__(
            self,
            f"hand-off written to {folder}: paste the prompt into the chat, upload the files listed in "
            f"its README, save the answer as {folder / 'reply.md'}, then run the command again",
        )


class HandoffBackend:
    """Writes each task to <root>/<key>/ (README.md, prompt.md, context_<i>.md, files/) and raises HandoffPending.
    Once reply.md exists there, the same call returns it, so re-running the command picks the answer up."""

    def __init__(self, root: Path, name: str = "handoff"):
        self.root, self.name = Path(root), name

    def folder(self, pdfs, prompt, texts) -> Path:
        """The task's folder, keyed on what the files contain, not their names: a lecture replaced by a new version
        of the same name is a new task, so an old reply is never reused for it."""
        h = hashlib.sha256("\n".join([prompt, *(texts or [])]).encode("utf-8"))
        for p in pdfs:
            h.update(hashlib.sha256(Path(p).read_bytes()).digest())
        return self.root / h.hexdigest()[:12]

    @staticmethod
    def upload_names(pdfs) -> list[str]:
        """A distinct name for each file to upload (two inputs can share a name, such as two units' slides)."""
        names, taken = [], set()
        for p in pdfs:
            p, k, name = Path(p), 1, Path(p).name
            while name.lower() in taken:
                k += 1
                name = f"{p.stem}_{k}{p.suffix}"
            taken.add(name.lower())
            names.append(name)
        return names

    def generate(self, pdfs, prompt, texts=None, temperature=0.3, search=False) -> str:
        d = self.folder(pdfs, prompt, texts)
        reply = d / "reply.md"
        if reply.exists() and reply.read_text("utf-8").strip():
            return reply.read_text("utf-8").strip()
        (d / "files").mkdir(parents=True, exist_ok=True)
        names = self.upload_names(pdfs)
        for p, name in zip(pdfs, names, strict=True):
            shutil.copyfile(p, d / "files" / name)
        for i, t in enumerate(texts or []):
            (d / f"context_{i + 1}.md").write_text(t, "utf-8")
        (d / "prompt.md").write_text(prompt, "utf-8")
        files = [f"files/{n}" for n in names] + [f"context_{i + 1}.md" for i in range(len(texts or []))]
        (d / "README.md").write_text(
            "# Hand-off\n\n1. Start a new chat. Upload these files:\n" + "".join(f"   - {f}\n" for f in files)
            + "2. Paste the whole of prompt.md as your message" + (" (web search allowed)" if search else "") + ".\n"
            "3. Save the complete answer, unchanged, as reply.md in this folder.\n"
            "4. Run the same command again: it reads reply.md and checks it.\n", "utf-8")
        (d / "task.json").write_text(json.dumps({"files": files, "temperature": temperature, "search": search},
                                                indent=1), "utf-8")
        raise HandoffPending(d)

    def model(self) -> str:
        return self.name


def _say(msg: str) -> None:
    print(msg, flush=True)


def with_retries(fn, *a, tries: int = 3, wait_s: int | None = None, log: Callable[[str], None] = _say, **kw):
    """A model call, retried on transient failures (agy timeout or crash). Quota exhaustion, a pending hand-off and
    a missing agent program are not retried. The wait between tries is AI_RETRY_WAIT_S seconds (default 30)."""
    import os

    from pipeline_academic import gemini
    if wait_s is None:
        wait_s = int(os.environ.get("AI_RETRY_WAIT_S", "30"))
    for attempt in range(1, tries + 1):
        try:
            return fn(*a, **kw)
        except (gemini.DailyQuotaExhausted, HandoffPending):
            raise
        except RuntimeError as e:
            if type(e).__name__ == "AgentMissing":     # a setup problem: waiting won't fix it
                raise
            if attempt == tries:
                runlog.get(__name__).error("model call failed %d time(s), giving up: %s", tries, str(e)[:300])
                raise
            runlog.get(__name__).warning("model call failed (%s); retry %d/%d in %d s", str(e)[:300], attempt,
                                         tries - 1, wait_s)
            log(f"    model call failed ({str(e)[:150]}); retry {attempt}/{tries - 1} in {wait_s} s")
            time.sleep(wait_s)


def retrying(fn: Callable[..., str], **retry_kw) -> Callable[..., str]:
    """fn wrapped in with_retries, with the same call signature (for ai.tasks.run)."""
    return lambda *a, **kw: with_retries(fn, *a, **retry_kw, **kw)
