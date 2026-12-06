# User guide: setting up and running pipeline_academic

This is the complete operating manual. **To set the system up, follow [SETUP.md](SETUP.md)** (about 40 minutes,
step by step); this guide explains each part in depth, the daily loop, and what to do when something goes wrong. It
works for any degree: the examples use made-up units, and nothing depends on the subject. For why the system works the
way it does, read the README's "How it's built to help"; for the exam-sprint planner's fine detail, see the author's
record, [author/EXAM_SPRINT_SETUP.md](author/EXAM_SPRINT_SETUP.md).

Contents:
1. [What you get](#1-what-you-get)
2. [Install](#2-install)
3. [Where everything lives](#3-where-everything-lives)
4. [Configure your units](#4-configure-your-units)
5. [Choose your AI](#5-choose-your-ai)
6. [Bring your sources and notes](#6-bring-your-sources-and-notes)
7. [First run](#7-first-run)
8. [The Obsidian panel (Study loop)](#8-the-obsidian-panel-study-loop)
   - 8a. [Modes, assignments and quizzes](#8a-modes-assignments-and-quizzes)
9. [The daily loop](#9-the-daily-loop)
10. [Checks, mocks and the exam room](#10-checks-mocks-and-the-exam-room)
11. [Sharing with classmates](#11-sharing-with-classmates)
12. [Privacy and safety rules](#12-privacy-and-safety-rules)
13. [Setting up a fresh system: a practice checklist](#13-setting-up-a-fresh-system-a-practice-checklist)
14. [Troubleshooting](#14-troubleshooting)
15. [Command reference](#15-command-reference)

## 1. What you get

A closed feedback loop for each unit you take:

```
 your sources (slides, tutorials, notes)  ──►  recall prompts and exam-style problems per lecture
 you answer them on paper, scan them      ──►  the AI checks them against the slides, page by page
 the checks, marks and error log          ──►  knowledge gaps per lecture: gap, shaky, untested, solid
 the gaps and your exam dates             ──►  a study plan in your calendar, practice papers on your gaps
 before the exam                          ──►  an open-book handbook, or a notes sheet built from your gaps
```

Python does everything deterministic (planning, file routing, caching, checks). AI is used only for judgement, and
every AI reply that other steps depend on is validated before it is used. Everything lands as Markdown in an Obsidian
vault, where you read, tick and edit it. The system never overwrites your own notes.

## 2. Install

You need: Python 3.10 or newer (3.12 recommended), Obsidian (desktop), and git (optional but recommended).

**With uv** (it fetches Python for you; [SETUP.md](SETUP.md) step 2 has the one-line install):
```
uv venv --python 3.12
uv pip install -e ".[ai,google,canvas]"
```

**With conda:**
```
git clone <this repository> pipeline_academic
cd pipeline_academic
conda env create -f environment.yml
conda activate pipeline_academic
```

**With plain Python:**
```
python -m venv .venv
.venv\Scripts\activate            (macOS/Linux: source .venv/bin/activate)
python -m pip install -e ".[ai,google,canvas,dev]"
```

The Obsidian panel finds a `.venv` in this folder, or a conda environment called `pipeline_academic`, by itself.
`pip install -e .` also gives you the `pipeline-academic` command. Without installing, every command works as
`python scripts/<command>.py` or `python -m pipeline_academic <command>` (from `src/`).

Check the install at any time:
```
python scripts/pipeline.py doctor
```
It lists each check (Python, packages, config, vault, coursework folder, AI) with the fix for anything missing.

## 3. Where everything lives

| What | Where | Shared? |
|---|---|---|
| The code, prompts, tests, docs | this repository | public |
| Your config (units, targets, study hours, share patterns) | `config/` here (gitignored), or a folder in your vault set with `PIPELINE_CONFIG` | never |
| Machine settings and secrets (`.env`, `.secrets/`) | beside the code, gitignored | never |
| Caches, logs, drafts (`state/`), exports (`out/`) | beside the code, gitignored | never |
| Your notes and everything generated for you | your Obsidian vault (`VAULT_PATH`) | never, except what you export |
| Your coursework: slides, tutorials, scans | one folder per unit (`ONEDRIVE_COURSEWORK`, usually in OneDrive) | never |
| Material for classmates | a shared folder (`SHARE_PATH`), written only by `share_vault.py` | yes, by design |

Inside the vault, each unit has `units/<year>_<session>_<code>/` with `recall/`, `practice/`, `reference/`,
`exam_room/` and more ([VAULT_STANDARD.md](VAULT_STANDARD.md)). Start at `00_dashboard/Home`.

## 4. Configure your units

**The quickest way:** **Add a unit** in the panel, or `python scripts/pipeline.py add-unit --code BIOL1007 --name
"..." --exam 2027-06-14T09:00 --writing 120 --notes closed --slides <its slides folder>`. It asks only what you know
(the code and name, the exam's time and length, what you may bring, the slides folder, optionally what you study),
writes the unit's config and checks it. Then edit the file for anything more.

By hand, or to add more:

1. Unit configs go in `config/` (or in `<vault>/_pipeline/config/` with `PIPELINE_CONFIG` set to it).
2. One file per unit in `config/units/<year>_<session>_<code>.yaml`. `config.example/units/` shows every field. The
   ones that matter most:
   - `code` (any university's: letters, digits, `.`, `_` or `-`), `name`, `session` (e.g. `2027_s1`),
     `onedrive_folder`, and `student` (who the AI writes for, e.g. "a second-year nursing student");
   - `exam`: `start` (e.g. `2027-06-14T09:00`), `reading_min`, `writing_min`, `total_marks`, `conditions`,
     `materials`, `notes_sheet` (e.g. `1 x A4 double-sided`), and `format` (paste it from the exam information
     page: the mock writers use it to match the real paper);
   - `sources`: where your files are (section 6);
   - `confidence` (1 to 5): lower gets more study time;
   - `notation`: your own shorthand symbols (section 6).
3. Optional: `config/study_plan.yaml` (study hours, blocks, rest days, reminders, sleep, buffers; without it the
   example's settings apply) and `config/targets.yaml` (a target grade and a results spreadsheet; without it every
   unit gets the same weight in the plan).
4. Copy `.env.example` to `.env` and set at least `VAULT_PATH` and `ONEDRIVE_COURSEWORK`. Every setting is listed with
   what it does and its default, in `.env.example` and by `python scripts/pipeline.py settings`; `doctor` flags a
   name in `.env` that isn't a setting (usually a typo). At another university, also set `PIPELINE_TIMEZONE`,
   `UNIT_OUTLINE_URL` and `CANVAS_BASE` (the defaults are Sydney's).

A config with a mistake is named with the problem in plain words (for example "exam.writing_min: expected integer")
and that unit is left out until it is fixed; the other units keep working.

## 5. Choose your AI

Set `GEMINI_BACKEND` in `.env` (the example file starts you on `handoff`, which is free). All backends see the same
prompts and inputs, and their replies are checked the same way. How each one is called, what it can see, and how
they were tested: [AGENTS.md](AGENTS.md). What leaves your machine with each: [PRIVACY_AND_AI.md](PRIVACY_AND_AI.md).

| Backend | Setting | Good for | Cost and limits |
|---|---|---|---|
| Antigravity CLI | `GEMINI_BACKEND=agy`, `AGY_MODEL` | a Google AI Pro subscription; bulk work (recall files, transcription) | about 1,500 calls a day |
| Gemini API | `GEMINI_BACKEND=api`, `GEMINI_API_KEY` | quick start with a free key | free tier about 20 calls a day |
| Any agent CLI | `GEMINI_BACKEND=command` with `AI_AGENT=claude`, `codex` or `gemini`, or your own `AI_COMMAND` | Claude Code, Codex, Gemini CLI, or another agent you already pay for | your agent's plan |
| Hand-off | `GEMINI_BACKEND=handoff` | a chat-only AI (ChatGPT Edu, Claude.ai, Gemini in the browser) | your time: you paste each task |

**Using a different AI (the command backend).** Each call copies the inputs into a new temporary folder, writes the
task to `TASK.md`, runs the agent there with one instruction ("read TASK.md and reply with only the output"), and
takes its answer from standard output. The agent only ever sees copies of your files. Presets:

| `AI_AGENT` | Runs | Notes |
|---|---|---|
| `claude` | `claude -p --allowedTools Read --` | reads PDFs itself (Claude Code) |
| `codex` | `codex exec --skip-git-repo-check --sandbox read-only` | check how your version reads PDFs |
| `gemini` | `gemini -p` | the Gemini CLI |

Flags change between agent versions. If a preset doesn't fit yours, set `AI_COMMAND` to the full command line (the
instruction is added as the last argument), for example `AI_COMMAND="C:\Tools\agent.exe" --print`. `AI_TIMEOUT_S`
sets the time limit per call (default 1200). Try one small task first (section 13).

**Using a chat-only AI (hand-off).** A command that needs the AI stops with "hand-off written to
state/handoff/<id>/", and the panel says it is waiting for your chat AI, with a button that opens the folder. In it: `README.md` (what to do), `prompt.md` (paste it as your message), the files to
upload, and the text blocks. Save the AI's complete answer as `reply.md` in the same folder and run the same command
again: it reads the reply, checks it like any other, and carries on to the next task.

## 6. Bring your sources and notes

Every input is a glob under the unit's coursework folder, listed in the unit config's `sources:`. Check what the
system found at any time: `python scripts/unit_inputs.py --unit ABCD1234` (it reports missing, duplicated and
unread files, and stops mocks on a critical problem).

| Source | Config key | How it gets in |
|---|---|---|
| Lecture slides | `lectures` | PDFs; with Canvas, `canvas_sync.py` mirrors them into `canvas/<module>/` |
| Tutorial and problem sheets | `practice`, `tutorial_solutions` | PDFs; solutions are found by a "Solutions" heading |
| Your handwritten notes | `handwritten` | scanned or exported PDFs (OneNote: `export_onenote.py`; a tablet app: export PDFs to the folder) |
| Your typed notes or third-party notes | `reference` (default `xtra_resources/**/*.pdf`) | `convert_reference.py` turns them into Markdown notes |
| Exam information from students | `intel` (default `exam_info_research/**/*`) | screenshots and notes; `ingest_intel.py` rates each claim |
| Your scanned recall attempts | `recall_attempts` (default `summary_recall/recall_*.pdf`) | name them `recall_L<n>.pdf` |
| Your scanned practice attempts | `practice_attempts` (default `practice_q/*.pdf`) | `L<n>_practice_<k>.pdf` or `mock_exam_<n>_attempt.pdf` |
| Official exam documents | `scope` | e.g. the exam guide from Canvas |

**Handwritten notes.** `extract_handwriting.py` transcribes only your ink (not the printed slide) into
`sources/handwritten_<name>.md`, page by page, with your questions and corrections marked. Your shorthand is kept as
written; list your own symbols in the unit config so it reads them reliably:
```yaml
notation:
  - {symbol: "a Y with a dot under it", write: "ant", means: "antenna"}
```
Common shorthand (arrows, w/ and w/o, therefore and because, s.t., ditto marks) is known already. A circle with a
cross beside an answer (written `⊗`) means you wrote it with notes open; the recall check doesn't count it as recalled.

**Someone else's notes** (a classmate's, a tutor's summary): put the PDFs in `xtra_resources/`, run
`convert_reference.py`, and they become reference material for mocks and the handbook. They rank below the official
slides wherever they disagree.

## 7. First run

In the panel: **Add a unit** for each unit, **Update my plan**, then **More..., Prepare new lectures**. In a terminal,
the same:

```
python scripts/pipeline.py doctor        everything set up? fix what it lists
python scripts/pipeline.py add-unit ...  each unit (section 4)
python scripts/pipeline.py refresh       vault pages, marks, plan and calendar, pacing, links, knowledge gaps (no AI)
python scripts/gen_recall.py             recall prompts and exam-style problems per lecture (AI, once per lecture)
python scripts/install_plugin.py         the Obsidian panel (section 8)
```

`refresh` also reads your Google Calendar busy times first and pushes the new plan at the end when Google Calendar is
linked, syncs Canvas when `CANVAS_TOKEN` is set, and fetches the official unit outlines once. Those steps are
optional: one that fails is a warning, not a failed refresh. `gen_recall.py` makes one AI call per lecture and caches
by file content, so re-running costs nothing until a lecture changes.

**Your calendar.** The plan is `out/calendar/study_plan.ics`: import it into Google Calendar, Outlook or Apple Calendar
(into a calendar of its own, so you can replace it after the plan changes), or link Google Calendar
([GCAL_SETUP.md](GCAL_SETUP.md)) and every refresh pushes it. Each day's first block has a reminder 10 minutes before
(it says how to start), the evening review one 5 minutes before, and the other blocks none; change these under
`reminders:` in `study_plan.yaml` (null turns one off).

**The AI batch** for new slides and new scans: `python scripts/pipeline.py nightly` (on Windows, `scripts\nightly_ai.ps1`
runs it for Task Scheduler). It stops cleanly at the AI's quota or a waiting hand-off, and the next run resumes.

## 8. The Obsidian panel (Study loop)

**Install:** build once (`cd obsidian-plugin`, `npm install`, `npm run build`) or take `main.js` from a release, then
`python scripts/install_plugin.py`. It copies the plugin into your vault and fills in its settings (this folder and
the Python that ran it). In Obsidian: Settings, Community plugins, turn on **Study loop**. Desktop only.

**Use:** click the graduation cap in the left ribbon. The panel shows, top to bottom:
- the buttons:
  - **Update my plan** runs the daily refresh (section 7), with no AI and in about a minute;
  - **Check my attempts** checks the scans you added since last time;
  - **Practise my gaps** asks which unit, then writes a practice paper aimed at that unit's gap, shaky and untested
    lectures and opens it. The solutions are linked from inside the paper, so sit it first;
  - **More...** the toolbox: prepare new lectures, lecture examples as problems, transcribe handwritten notes, word on
    the street, check what the pipeline reads, the handbook and the notes sheet (draft and print), worked examples by
    type, and sharing with classmates (a preview, or for real after you confirm). Each says when to use it and
    whether it uses your AI;
- **Today**: the block under way, or the next one, with its steps;
- **Tonight's re-tests**: what to redo in the evening review, from the recall checks of the last 3 days, each a link
  to its check;
- **Your units**: the exam countdown, a progress line ("4 of 5 lectures checked, 2 solid, 1 gap to fix") and a chip
  for each gap and shaky lecture (click one to open its recall note), and **Add a unit**;
- **Next study blocks**, with the hours planned this week.

While an action runs, a log shows its progress, with a **Stop** button that ends the whole run (the AI agent too), and
the buttons are off so a second press can't start a second run. When it ends, the panel says what happened in one
sentence: done (with a note if an optional step, such as the calendar, didn't finish), stopped for now (the AI's quota:
finished work is kept, press it again after the reset; or a hand-off waiting for your chat AI, with **Open the
hand-off folder**), or didn't finish, with the reason. Every note it wrote or changed is listed as a link.

**Get started list:** if anything isn't set up, the panel shows the `doctor` checks with their fixes, **Check again**
and **Open plugin settings** instead of the cards. If the status can't be read, it says so and offers **Try again**. All actions are also in the command palette (no default hotkeys). The plugin
makes no network calls itself and stores no secrets: its only settings are two folder paths.

## 8a. Modes, assignments and quizzes

**Panel modes.** Four tabs at the top of the Study loop panel filter what you see to match the time of semester: **Semester planning**, **Regular study**, **Assignment help** and **Exam season**. The panel suggests a mode from the date of your first exam: **Exam season** within 28 days of it, **Semester planning** more than 98 days before it (or when no exams are configured), and **Regular study** otherwise. You can switch tabs at any time.

Inside each mode, actions sit in two groups: **No AI** (nothing goes to an AI) and **Uses AI**. Every AI action carries a sparkles icon. A search box reaches every action from any mode, so nothing is hidden.

**Marks page refresh buttons.** At the top of `00_dashboard/marks.md`, the plugin draws two buttons: **Refresh marks** (a few seconds: re-reads your results workbook and updates the marks page) and **Refresh marks and re-plan** (about a minute: does the same, then re-plans your study blocks). Neither uses AI.

**Subject planner.** For University of Sydney degrees only, `pipeline.py tool planner` (or the panel in Semester planning mode) reads the public degree rules configured in `config/degree.yaml` and writes `00_dashboard/subject_planner.md` showing remaining requirements and eligible units. It uses no AI, and your completed units and results stay on your computer.

**Assignments and quizzes in the unit config.** List assessed tasks in the unit's YAML file under `assignments:` and `quizzes:` with a name, an ISO date and time (`due` or `closes`), and whether the task's rules allow AI (`allowed`, `not allowed` or `unknown`; optional `brief`, `working` and `files` paths can point to task files):

```yaml
assignments:
  - name: Assignment 1
    due: 2027-04-10T23:59
    ai: allowed
quizzes:
  - name: Quiz 1
    closes: 2027-03-28T23:59
    ai: not allowed
```

**Assignment help (two gears).** Run `pipeline.py assignment --unit X --assignment SLUG` (or open the task in Assignment help mode):
- **Gear 1 (hints):** reviews your own working part by part and gives hints without full solutions, only where the assignment's rules allow AI (`ai: allowed`).
- **Gear 2 (full help):** unlocks only after you switch with `pipeline.py gear --unit X --assignment SLUG --to 2` (never automatic) and only where `ai: allowed`. It writes an AI-use declaration recording when you switched.

**Quiz checker.** Run `pipeline.py quiz --unit X --quiz SLUG` to compare your answers against your slides. It runs after the quiz `closes` time, or while the quiz is open only where its rules allow AI (`ai: allowed`). A check run while the quiz is still open is marked AI-assisted in its note.

For what leaves your computer and the academic-integrity rules around assessed work, see [PRIVACY_AND_AI.md](PRIVACY_AND_AI.md).

## 9. The daily loop

1. **Look at today's block** (the panel's Today card, `00_dashboard/study_plan.md`, or your calendar, whose reminder
   before the day's first block says how to start). Each block says what to do: coverage (a lecture or two), practice
   (mixed timed problems), or simulation (a full paper).
2. **Attempt first, on paper.** For coverage: answer the recall prompts with the book closed, numbered like the
   prompts, and scan to `summary_recall/recall_L<n>.pdf`. Then open the slides and fix the gaps in a different colour.
3. **Log every lost mark** in `practice/error_log.md`.
4. **Update:** "Check my attempts" (or `pipeline.py mark`), then "Update my plan" (or `pipeline.py refresh`). A good
   recall check ticks the lecture in `00_dashboard/progress.md`; you can also tick by hand.
5. **Evening review:** redo the items on the panel's Tonight's re-tests card. Sunday is a rest day by default
   (except just before an exam): no blocks, no review.

Missed a day? Nothing to clean up: the plan re-spreads the remaining work from now.

## 10. Checks, mocks and the exam room

- **Recall check** (`grade_recall.py`): a verdict per prompt (correct, partial, wrong, not attempted, or deferred to
  your notes sheet) with the slide page, misconceptions and tonight's re-test list. It feeds the error log, the
  notes-sheet to-do list, the progress tick and the knowledge gaps.
- **Practice check** (`grade_practice.py`): marks per part as a marker would give them, the first error in each
  part, your time against the allocation, and habits to fix. Put a `.txt` note beside the scan (same name) to say how
  you sat it.
- **Mock exams** (`gen_practice_exam.py --unit X`, or "Practise my gaps"): the real paper's format, written section
  by section, checked for repeats, givens that give away answers, and multiple-choice cues, with solutions re-solved
  by a second pass. On request only. Each mock has a stable ID for the class results.
- **Knowledge gaps** (`knowledge_gaps.py`, every refresh): per lecture, from your own attempts only. Untested is not
  the same as known.
- **Exam room:** an open-book handbook with an A-Z index (`build_handbook.py --unit X --draft`, then `--pdf`), worked
  examples by question type (`worked_examples.py`), or for a restricted exam a notes sheet that spends its space on
  your gaps (`build_cheatsheet.py --unit X --draft`, then `--pdf`). Build these only when you need them.
- **After an exam**, the unit is frozen: no command changes it unless you add `--allow-sat`.

## 11. Sharing with classmates

`share_vault.py` exports recall files, mocks with solutions, outlines and the study method to a shared folder,
cleaned of anything personal (a personal-data scan refuses to write if anything is left). Classmates run `peer.py`
from the shared folder (it needs only Python) to record their marks per question, report errors, and see class
results. Results are pseudonymous, and nothing but the count is published below 5 attempts. Details:
[SHARING.md](SHARING.md).

## 12. Privacy and safety rules

- Your marks, notes, config and accounts never go into the repository or the shared folder. Commands that touch marks
  print counts, not marks; reports with marks are written to your private folder with `share: never`.
- Nothing the pipeline writes replaces a note of yours: generated pages are its own, starters are created only if
  missing, and replaced versions move to `_archive/`.
- `python scripts/check_personal.py --install-hook` (once per clone) checks every commit for personal data and
  emojis, and runs the linter and tests on code changes.
- AI agents work on copies in temporary folders, never on your files.

## 13. Setting up a fresh system: a practice checklist

Use this to try another AI agent or someone else's notes without touching your real setup.

1. **A separate world.** Clone the repository to a new folder. Make a new empty vault folder and open it in Obsidian
   once. Make a coursework folder with one unit folder in it. A new clone has its own empty `.secrets/`, so it can't
   reach your real Google Calendar; if you reuse your main clone instead, point `PIPELINE_SECRETS` at an empty folder
   (and every other location setting at the trial's folders) first.
2. **A separate config.** Copy `config.example/` to the clone's `config/`, keep one unit, set its `onedrive_folder`.
   In the clone's `.env`: `VAULT_PATH`, `ONEDRIVE_COURSEWORK`, and the AI backend you are testing.
3. **Sources.** Put two or three lecture PDFs in the unit folder and point `sources.lectures` at them. For someone's
   notes: their handwritten PDFs under `handwritten`, typed notes in `xtra_resources/`.
4. **Check:** `python scripts/pipeline.py doctor`, then `python scripts/unit_inputs.py --unit <CODE>`.
5. **One small AI task first:** `python scripts/gen_recall.py --unit <CODE>` (one call per lecture). Open the recall
   file: are the page references right, are the prompts about the slides?
6. **Then the rest:** `scaffold_vault.py`, `pipeline.py refresh`, `extract_handwriting.py` for notes,
   `install_plugin.py --vault <new vault>`, and one mock (`gen_practice_exam.py --unit <CODE>`).
7. **Compare backends** on the same unit: the recall file, a transcription and a mock from each. Note which agent
   reads PDFs well, which follows the output format, and how long each call takes (`state/mock_logs/` has timings).

## 14. Troubleshooting

| Symptom | Fix |
|---|---|
| A command says a unit config has problems | Fix the field it names (`config.example/units/` shows the format) |
| "exam sat ... frozen, nothing changed" | Expected after the exam; add `--allow-sat` only if you mean to change it |
| "STOPPED: daily ... quota exhausted" | Wait for the reset; finished work is cached and the same command resumes |
| "hand-off written to ..." | Paste the task into your chat AI, save `reply.md` there, run the command again |
| The agent backend fails or answers nothing | Run its command by hand with a short prompt; adjust `AI_COMMAND`; raise `AI_TIMEOUT_S` |
| An AI step is slow, or you want to know which agent answered | `state/logs/pipeline.log` has one line per AI call (backend, agent, time, reply size; never the text) and every retry. `PIPELINE_LOG_LEVEL=info` shows them as they happen |
| A reply "was unusable twice" | The text is saved but not filed; it is tried again on the next run |
| unit_inputs reports CRITICAL | A lecture is missing or duplicated: fix the `sources` globs before making mocks |
| The panel shows "Get started" | Follow the fixes listed; press Check again |
| The panel can't find Python | It looks in this folder's `.venv` and in a conda environment called `pipeline_academic`; otherwise set the full path in the plugin settings |
| "Update my plan: done. Note: Google Calendar busy times weren't refreshed" | Your Google login expired (it lasts 7 days in testing mode): `python scripts/gcal_sync.py auth --discover --events`. The plan was made with the last saved busy times |
| "waiting for your chat AI" | Press Open the hand-off folder, upload its files, paste `prompt.md`, save the answer as `reply.md` there, and press the same button again |
| doctor: "every name in .env is a setting" isn't ready | A name in `.env` isn't a setting: usually a typo. `python scripts/pipeline.py settings` lists the real ones |
| A command ends with exit code 2 | Stopped on purpose (the AI's quota, or a waiting hand-off): run it again later. 1 means something failed; the FAIL line says what |
| Something failed in a nightly run | `state/logs/errors.log` has the full traceback of every failure a run survived |
| "is open in another program" | Close the PDF or file in that program and run again |

## 15. Command reference

`python -m pipeline_academic --help` lists every command; each has `--help`. Commands that change a unit take
`--unit CODE` and respect the freeze.

| Command | What it does | AI |
|---|---|---|
| `pipeline.py doctor / status / refresh / mark / practice` | setup checks; state; daily refresh; mark scans; a new mock | mark, practice |
| `pipeline.py nightly` | the AI batch: new recall files, examples, transcriptions, checks, exam intel (resumable) | yes |
| `pipeline.py init` | guided first setup: writes `.env`, offers the first unit and the panel | no |
| `pipeline.py add-unit` | a new unit from a few answers (asks you when run with no options) | no |
| `pipeline.py assignment --unit X --assignment SLUG` | assignment help in its current gear | yes |
| `pipeline.py gear --unit X --assignment SLUG --to 1\|2` | switch gear (2 only where its rules allow AI) | no |
| `pipeline.py quiz --unit X --quiz SLUG` | check a quiz against the slides (gated by its rules) | yes |
| `pipeline.py tool <name> --unit X` | one toolbox tool (the panel's More...; `status --json` lists them) | some |
| `pipeline.py settings` | every setting, and which are set (`--env-example` writes `.env.example`) | no |
| `scaffold_vault.py` | vault structure and unit pages (never overwrites) | no |
| `unit_inputs.py` | what the system found for each input, and problems | no |
| `canvas_sync.py` | Canvas marks, feedback, announcements, the module files mirror | no |
| `fetch_unit_outline.py` | official unit outlines | no |
| `export_onenote.py` | OneNote sections to PDF (Windows, OneNote desktop) | no |
| `extract_handwriting.py` | transcribe your ink notes | yes |
| `convert_reference.py` | third-party notes to Markdown | yes |
| `gen_recall.py` | recall prompts and exam-style problems per lecture | yes |
| `grade_recall.py`, `grade_practice.py` | check scanned recall and practice attempts | yes |
| `gen_practice_exam.py` | mock exams with checked solutions | yes |
| `ingest_intel.py` | exam information from students, rated by confidence | yes |
| `lecture_examples.py`, `worked_examples.py` | the slides' own examples; worked examples by type | yes |
| `build_handbook.py`, `build_cheatsheet.py` | the exam-room handbook; the restricted-exam notes sheet | draft only |
| `reconstruct_exam.py` | reconstruct a sat exam from your recall of it | yes |
| `marks.py`, `plan_study.py`, `gcal_sync.py` | marks needed; the study plan; Google Calendar | no |
| `knowledge_gaps.py`, `results_insights.py` | gaps per lecture; private patterns in your results | no |
| `link_slides.py`, `link_tutorials.py`, `pace_recall.py`, `adopt_sources.py` | vault links, slide copies, exam pace, adopting new sources | no |
| `share_vault.py`, `peer.py` | the classmates' export; the classmates' tool | no |
| `check_vault.py`, `migrate_vault.py` | vault standard check; move a unit to the current layout | no |
| `install_plugin.py` | install the Obsidian panel | no |
| `check_personal.py`, `check_no_emoji.py` | commit checks | no |
