# How the AI is called

Every AI task in the pipeline goes through one function, `gemini.generate(pdfs, prompt, texts)` (the name is
historical: it isn't Gemini-only). `GEMINI_BACKEND` in `.env` picks who answers. The rest of the pipeline doesn't know
or care which one it was: each reply is checked the same way, and filed the same way.

```
 a command (Check my attempts, Prepare new lectures, ...)
   └─ ai.tasks.run(task, ...)            validates the reply (a JSON summary block, a list of questions ...);
        └─ with_retries(...)             asks once more if it's malformed; 3 tries for a passing failure
             └─ gemini.generate(...)     one line in state/logs/pipeline.log per call (sizes, time; never text)
                  ├─ handoff   a folder you take to any chat AI
                  ├─ command   an agent program: Claude Code, Codex, Gemini CLI, or your own
                  ├─ agy       Google's Antigravity CLI
                  └─ api       the Gemini API
```

## What each backend gets and returns

### handoff: any chat AI, by hand

The task is written to `state/handoff/<id>/`: `prompt.md` (paste it as your message), `files/` and `context_N.md`
(upload them), a `README.md` saying exactly that, and `task.json`. The command then stops with
"STOPPED: hand-off written to ...", and the panel shows **Open the hand-off folder**. Save the chat's whole answer as
`reply.md` in that folder and run the same action again: it reads the reply, checks it and files it.

- The folder is named after what the task contains (the prompt and the files' bytes), so a lecture replaced by a new
  version is a new task and an old reply is never reused for it.
- Two inputs with the same name are kept apart (`slides.pdf`, `slides_2.pdf`).
- Free, and works with whatever chat your university provides. One paste per task: fine for checking attempts, slow
  for preparing a whole semester of lectures.

### command: an agent program

The pipeline makes a temporary folder holding **copies** of the input files (`00_<name>.pdf`, ...) and the text blocks
(as `.md` files), and `TASK.md` with the prompt and these rules: read every input completely, don't create or change
files, don't run commands, answer with only the output asked for. It then runs the agent in that folder, with no
input on stdin and a time limit (`AI_TIMEOUT_S`, default 20 minutes), and its standard output is the answer.

| `AI_AGENT` | The command line it runs |
|---|---|
| `claude` | `claude -p --allowedTools Read -- "<instruction>"` (with `WebSearch WebFetch` added when a task may search) |
| `codex` | `codex exec --skip-git-repo-check --sandbox read-only "<instruction>"` |
| `gemini` | `gemini -p "<instruction>"` |

The instruction is the same for all: "Your task is in the file TASK.md in the current folder. Read it and every input
file it lists, then reply with only the output it asks for."

**Your own agent:** set `AI_COMMAND` to its command line instead (quote a path with spaces). It is run in the task
folder with the instruction as its last argument, and whatever it prints is the answer. Any agent that can read the
files in its working folder and print an answer works.

What the agent can see: it is started in the task folder and told to stay there, and the presets allow reading only
(Claude Code: the Read tool; Codex: a read-only sandbox). Reading is not limited to that folder by the agents
themselves, so run only agents you trust with your files.

### agy: Google's Antigravity CLI

`agy -p "<task>" --model <AGY_MODEL> --add-dir <task folder> --output-format json --print-timeout <AGY_TIMEOUT_S>s`,
in a task folder like the one above. agy answers with a JSON status; an empty answer (agy stopped to use a tool) is
asked for once more, and an answer agy wrote to a linked file instead of replying is recovered from that file.

agy renames its models when it updates itself. If `AGY_MODEL` names one it no longer offers, the pipeline uses the
nearest one it does, with a warning, and `doctor` says what to set.

### api: the Gemini API

The Google Gen AI SDK with `GEMINI_API_KEY`: PDFs are sent inline (or through the Files API when large, then deleted),
and a busy or exhausted model falls back to the next in `GEMINI_FALLBACK_MODELS`. The free tier allows about 20
calls a day per model.

## When a call doesn't work

| What happened | What the pipeline does | What you see |
|---|---|---|
| A passing failure: a timeout, a crash, a per-minute rate limit, an overloaded model | tries again, 3 times in all, `AI_RETRY_WAIT_S` apart | nothing, unless all 3 fail |
| The daily or subscription limit is used up | stops; finished work is kept and the same action resumes | "AI quota used up for now", exit code 2 |
| A hand-off is waiting | stops, with the folder | "waiting for your chat AI", exit code 2 |
| The reply doesn't follow the format | asks once more, saying what was wrong; a second bad reply is saved but not filed | "the reply's summary was unusable twice", exit 1 |
| The agent program isn't installed | stops at once (waiting won't fix it) | "program ... not found (install it, or fix AI_COMMAND)" |
| Anything else for one attempt | that attempt fails, the next still runs | one FAIL line, exit code 1; the traceback is in `state/logs/errors.log` |

## Tested

Live end-to-end runs of **Check my attempts** on a synthetic unit (slides with real content, a typed attempt with one
answer right, one wrong and one incomplete), 2026-12-02 and 2026-12-03:

| Backend | Result |
|---|---|
| `handoff` | the folder was written; a pasted reply was read, checked and filed |
| `agy` (`gemini-4-neon-medium`) | valid check in 52 s, with the right slide pages |
| `command` with `AI_AGENT=claude` (Claude Code) | valid check in 37 s, the same verdicts as agy. The first run found the preset losing its instruction, now fixed |
| `command` with `AI_AGENT=codex` or `gemini` | not run here (neither was installed); the presets follow each tool's own documentation |
| `api` | not run in these trials; it is the oldest backend and has run the most |

Structured output was also tested with agy on a whole 10-question mock exam: the reply came back schema-valid on the
first try, with all of its 1,092 LaTeX commands intact.

To try a backend yourself, set it in `.env` and run **Check my attempts** on one scanned attempt; with
`PIPELINE_LOG_LEVEL=info` each call's line (backend, time, reply size) also shows on screen.
