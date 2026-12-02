# User guide: setting up and running pipeline_academic

This is the complete operating manual, from an empty machine to the daily study loop. It works for any degree:
the examples use engineering units, but nothing depends on the subject. For why the system works the way it does, read
the README's "Design principle"; for the exam-sprint planner's fine detail, see the author's record, [author/EXAM_SPRINT_SETUP.md](author/EXAM_SPRINT_SETUP.md).

Contents:
1. [What you get](#1-what-you-get)
2. [Install](#2-install)
3. [Where everything lives](#3-where-everything-lives)
4. [Configure your units](#4-configure-your-units)
5. [Choose your AI](#5-choose-your-ai)
6. [Bring your sources and notes](#6-bring-your-sources-and-notes)
7. [First run](#7-first-run)
8. [The Obsidian panel (Study loop)](#8-the-obsidian-panel-study-loop)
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

**With conda** (recommended):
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

1. Copy `config.example/` to `config/` (or to `<vault>/_pipeline/config/` and set `PIPELINE_CONFIG` to it).
2. One file per unit in `config/units/<year>_<session>_<code>.yaml`. `config.example/units/` shows every field. The
   ones that matter most:
   - `code`, `name`, `session` (e.g. `2027_sc1`), `onedrive_folder`;
   - `exam`: `start` (e.g. `2027-06-14T09:00`), `reading_min`, `writing_min`, `total_marks`, `conditions`,
     `materials`, `notes_sheet` (e.g. `1 x A4 double-sided`), and `format` (paste it from the exam information
     page: the mock writers use it to match the real paper);
   - `sources`: where your files are (section 6);
   - `confidence` (1 to 5): lower gets more study time;
   - `notation`: your own shorthand symbols (section 6).
3. `config/targets.yaml`: your target grade and the results spreadsheet; `config/study_plan.yaml`: study hours,
   blocks, sleep, buffers.
4. Copy `.env.example` to `.env` and set at least `VAULT_PATH` and `ONEDRIVE_COURSEWORK`. At another university, also
   set `PIPELINE_TIMEZONE`, `UNIT_OUTLINE_URL`, `CANVAS_BASE` and `SHARE_NAME` (the defaults are Sydney's).

A config with a mistake is named with the problem in plain words (for example "exam.writing_min: expected integer")
and that unit is left out until it is fixed; the other units keep working.

## 5. Choose your AI

Set `GEMINI_BACKEND` in `.env`. All backends see the same prompts and inputs, and their replies are checked the same
way.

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
| `claude` | `claude -p --allowedTools Read` | reads PDFs itself |
| `codex` | `codex exec --skip-git-repo-check --sandbox read-only` | check how your version reads PDFs |
| `gemini` | `gemini -p` | the Gemini CLI |

Flags change between agent versions. If a preset doesn't fit yours, set `AI_COMMAND` to the full command line (the
instruction is added as the last argument), for example `AI_COMMAND="C:\Tools\agent.exe" --print`. `AI_TIMEOUT_S`
sets the time limit per call (default 1200). Try one small task first (section 13).

**Using a chat-only AI (hand-off).** A command that needs the AI stops with "hand-off written to
state/handoff/<id>/". In that folder: `README.md` (what to do), `prompt.md` (paste it as your message), the files to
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

```
python scripts/pipeline.py doctor        everything set up? fix what it lists
python scripts/scaffold_vault.py         unit pages, logs, progress page, dashboard (never overwrites)
python scripts/fetch_unit_outline.py     the official unit outlines (if your university publishes them)
python scripts/gen_recall.py             recall prompts and exam-style problems per lecture (AI, once per lecture)
python scripts/pipeline.py refresh       marks, plan, vault pages, pacing, slide links, knowledge gaps (no AI)
python scripts/install_plugin.py         the Obsidian panel (section 8)
```

`gen_recall.py` makes one AI call per lecture and caches by file content, so re-running costs nothing until a lecture
changes. On Windows, `scripts\refresh.ps1` runs the whole daily refresh (Canvas, calendar, plan, vault) and
`scripts\nightly_ai.ps1` the AI batch (new recall files, transcriptions, checks).

## 8. The Obsidian panel (Study loop)

**Install:** build once (`cd obsidian-plugin`, `npm install`, `npm run build`) or take `main.js` from a release, then
`python scripts/install_plugin.py`. It copies the plugin into your vault and fills in its settings (this folder and
the Python that ran it). In Obsidian: Settings, Community plugins, turn on **Study loop**. Desktop only.

**Use:** click the graduation cap in the left ribbon. The panel shows:
- three buttons:
  - **Update my plan** runs the daily refresh, with no AI and in about a minute;
  - **Check my attempts** marks the scans you added since last time;
  - **Practise my gaps** asks which unit, then writes a practice paper aimed at that unit's gap, shaky and untested
    lectures and opens it. The solutions are linked from inside the paper, so sit it first.
- one card per unit: the days to the exam, and chips for each gap, shaky and untested lecture (click one to open the
  knowledge-gaps note);
- your next study blocks.

While an action runs, a log shows its progress, with a **Stop** button. When it ends, every note it wrote or changed
is listed as a link. If the AI quota runs out, the panel says so in words: finished work is kept, and the same action
resumes later.

**Get started list:** if anything isn't set up, the panel shows the `doctor` checks with their fixes and a **Check
again** button instead of the cards. All actions are also in the command palette (no default hotkeys). The plugin
makes no network calls itself and stores no secrets: its only settings are two folder paths.

## 9. The daily loop

1. **Look at today's blocks** (the panel, `00_dashboard/study_plan.md`, or your calendar). Each block says what to do:
   coverage (a lecture or two), practice (mixed timed problems), or simulation (a full paper).
2. **Attempt first, on paper.** For coverage: answer the recall prompts with the book closed, numbered like the
   prompts, and scan to `summary_recall/recall_L<n>.pdf`. Then open the slides and fix the gaps in a different colour.
3. **Log every lost mark** in `practice/error_log.md`.
4. **Update:** "Check my attempts" (or `pipeline.py mark`), then "Update my plan" (or `pipeline.py refresh`). A good
   recall check ticks the lecture in `00_dashboard/progress.md`; you can also tick by hand.
5. **Evening review:** redo the "Re-test tonight" items from the day's checks.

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
   once. Make a coursework folder with one unit folder in it.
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
| The panel can't find Python | Set its full path in the plugin settings (a conda environment's `python.exe`) |
| Something failed in a nightly run | `state/logs/errors.log` has the full traceback of every failure a run survived |
| "is open in another program" | Close the PDF or file in that program and run again |

## 15. Command reference

`python -m pipeline_academic --help` lists every command; each has `--help`. Commands that change a unit take
`--unit CODE` and respect the freeze.

| Command | What it does | AI |
|---|---|---|
| `pipeline.py doctor / status / refresh / mark / practice` | setup checks; state; daily refresh; mark scans; a new mock | mark, practice |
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
