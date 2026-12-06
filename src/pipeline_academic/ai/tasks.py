"""AI tasks whose replies are checked before anything uses them (docs/REFACTOR_PLAN.md, R3).

A task turns a reply into validated data or raises MalformedReply with every problem found. run() asks the model
once more, telling it what was wrong, and raises if the second reply is malformed too. The error keeps the last
reply, so a caller can still save the text for you to read; it must not file it as done.

Tasks converted so far: the recall check and the practice check (Markdown + a JSON summary), and the mock solution
check (the solutions must come back complete). Mock writing keeps its own rewrite loop in mock_writer.build.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field

from pipeline_academic import runlog
from pipeline_academic.ai import schema
from pipeline_academic.vault import paper

SUMMARY = re.compile(r"```json\s*(\{.*?\})\s*```\s*$", re.S)
LOG = runlog.get(__name__)
RETRY_NOTE = ("\n\nYOUR PREVIOUS REPLY COULD NOT BE USED: {problems}. Write the whole reply again, following the "
              "required format exactly.")


class MalformedReply(ValueError):
    def __init__(self, task: str, problems: list[str], reply: str):
        self.task, self.problems, self.reply = task, problems, reply
        super().__init__(f"{task}: " + "; ".join(problems[:5]) + (" ..." if len(problems) > 5 else ""))


def split_summary(text: str) -> tuple[str, str | None]:
    """(Markdown before the closing ```json block, the block's JSON text) or (text, None) without one."""
    m = SUMMARY.search(text)
    return (text[:m.start()].rstrip(), m.group(1)) if m else (text, None)


@dataclass(frozen=True)
class Task:
    name: str
    parse: Callable[[str, object], object]          # (reply, context) -> data; raises MalformedReply

    def check(self, reply: str, context=None):
        return self.parse(reply, context)


def summary_task(name: str, schema_name: str) -> Task:
    """A reply in Markdown that ends with a ```json summary; -> (markdown, summary dict)."""
    sch = schema.load(schema_name)

    def parse(reply: str, context=None) -> tuple[str, dict]:
        md, raw = split_summary(reply)
        if raw is None:
            raise MalformedReply(name, ["no ```json summary block at the end (cut off?)"], reply)
        try:
            data = json.loads(raw)
        except ValueError as e:
            raise MalformedReply(name, [f"the JSON summary does not parse ({e})"], reply) from None
        problems = schema.errors(data, sch, "summary")
        if problems:
            raise MalformedReply(name, problems, reply)
        return md, data

    return Task(name, parse)


def _solution_check(reply: str, context) -> str:
    """The checked solutions must start with a heading and keep every question of the solutions sent."""
    reply = reply.strip()
    sent = set(paper.question_blocks(context or ""))
    got = set(paper.question_blocks(reply))
    problems = []
    if not reply.startswith("#"):
        problems.append("the reply does not start with the solutions (a '#' heading)")
    if sent - got:
        problems.append("missing " + ", ".join(f"Q{k}" for k in sorted(sent - got)))
    if problems:
        raise MalformedReply("solution check", problems, reply)
    return reply


RECALL_CHECK = summary_task("recall check", "recall_check")
PRACTICE_CHECK = summary_task("practice check", "practice_check")
SOLUTION_CHECK = Task("solution check", _solution_check)


@dataclass
class Attempts:
    """What happened in one run(): the problems of each rejected reply (for logs and messages)."""
    rejected: list[list[str]] = field(default_factory=list)


def run(task: Task, generate: Callable[..., str], pdfs, prompt: str, texts=None, context=None,
        attempts: Attempts | None = None, **kw):
    """generate(pdfs, prompt, texts=texts, **kw), validated by the task; one more call if the reply is malformed."""
    reply = generate(pdfs, prompt, texts=texts, **kw)
    try:
        return task.check(reply, context)
    except MalformedReply as e:
        if attempts is not None:
            attempts.rejected.append(e.problems)
        LOG.warning("%s: reply rejected (%s); asking once more", task.name, "; ".join(e.problems[:5]))
        retry = prompt + RETRY_NOTE.format(problems="; ".join(e.problems[:5]))
    reply = generate(pdfs, retry, texts=texts, **kw)
    try:
        return task.check(reply, context)
    except MalformedReply as e:
        if attempts is not None:
            attempts.rejected.append(e.problems)
        LOG.error("%s: second reply rejected too (%s)", task.name, "; ".join(e.problems[:5]))
        raise
