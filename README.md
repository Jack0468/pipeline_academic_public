# pipeline_academic

A study system for university units, built around retrieval and timed practice. Python does the deterministic
work: planning, file routing, caching and exports. AI (Gemini, through the Antigravity CLI or the API) is used only
for judgement: recall questions from lecture slides, handwriting transcription, mock exams with checked solutions,
marking scanned attempts, and an exam handbook. Everything lands as Markdown in an Obsidian vault.

It was built for one student's units at the University of Sydney and is being turned into something classmates can
run on their own units, by changing configuration and not code. See [docs/REFACTOR_PLAN.md](docs/REFACTOR_PLAN.md).

## Design principle

**A closed feedback loop for a student's learning:** you attempt, the attempt is checked against the course's own
material, you see exactly what you don't know yet, and you practise that, on a plan that keeps a steady routine
instead of sprints and cramming. The rules that follow from it:

- **The attempt comes first, by hand.** Doing a thing by hand and doing it with AI are different skills; solving by
  hand when a machine could is how you build your own understanding. AI checks, explains and generates practice. It
  does not do the work, and in practice it gives hints only (`prompts/hint_tutor.md`).
- **Evidence over feeling.** What you know comes from your attempts (recall checks, marked practice, the error log),
  never from re-reading or from work done with AI help (`knowledge_gaps.py`).
- **A tutor between tutorials, not a replacement.** The system is an extra port of call, so the time with real
  tutors goes to teaching and mentoring. Pen and paper stay.
- **A sustainable routine.** Plan from before the semester starts, spread the load, keep rest days, and move peaks
  earlier rather than cram (docs/IDEAS_RESEARCH.md, section 6).
- **Your data stays yours.** The code is public; your notes, marks and config live in your vault and in gitignored
  files beside the code. The group share holds practice material and class aggregates only.

The research behind each feature and the roadmap: [docs/IDEAS_RESEARCH.md](docs/IDEAS_RESEARCH.md). The front-end
decision: [docs/FRONTEND_OPTIONS.md](docs/FRONTEND_OPTIONS.md).

## What it does

| Part | What | Command |
|---|---|---|
| Recall material | per lecture: free-recall prompts, exam-style problems with marks and time allocations, traps | `gen_recall.py` |
| Mock exams | full papers in the real format, solutions re-solved by a second pass, never reusing practised problems | `gen_practice_exam.py` |
| Marking | your scanned recall and practice attempts, marked per part, with the first error and the fix | `grade_recall.py`, `grade_practice.py` |
| Study plan | blocks around your Google Calendar, weighted by the exam mark each unit needs | `plan_study.py`, `gcal_sync.py` |
| Knowledge gaps | per lecture: gap, shaky, solid or untested, from your own checks and error log; the notes sheet spends its space on the gaps | `knowledge_gaps.py` |
| Exam room | an open-book textbook with an A-Z index, worked examples by question type, and a restricted-exam notes sheet | `build_handbook.py`, `worked_examples.py`, `build_cheatsheet.py` |
| Handwriting | your annotated notes transcribed to Markdown, reading your own shorthand (`notation:` in the unit config) | `extract_handwriting.py` |
| Your results | private patterns across your units: by kind of assessment, coursework against exams | `results_insights.py` |
| Peer share | a cleaned copy for classmates in a shared OneDrive folder; classmates send back practice marks with `peer.py`, and only class aggregates are published | `share_vault.py`, `peer.py` |

## Getting started

**The full operating manual is [docs/USER_GUIDE.md](docs/USER_GUIDE.md)**: install, configuration, choosing an AI (agy, the Gemini API, any agent CLI such as Claude Code or Codex, or a hand-off to a chat AI), bringing your own notes, the Obsidian panel, the daily loop, and a checklist for setting up a fresh system. In short:

1. `conda env create -f environment.yml`, then `conda activate pipeline_academic`.
2. Copy `config.example/` to `config/` and edit it: one YAML file per unit (`config/units/`), your study hours
   (`study_plan.yaml`), your targets (`targets.yaml`) and the patterns that name you (`share.yaml`). `config/` is
   gitignored, so your details never get committed. To keep it somewhere private and versioned instead (for example a folder in your
   Obsidian vault, under git), set `PIPELINE_CONFIG` to that folder in `.env`.
3. Copy `.env.example` to `.env` for the AI backend and calendar settings
   ([docs/GEMINI_SETUP.md](docs/GEMINI_SETUP.md), [docs/GCAL_SETUP.md](docs/GCAL_SETUP.md)).
4. `python scripts/pipeline.py doctor` lists anything still to set up, with the fix.
5. `python scripts/scaffold_vault.py`, `python scripts/gen_recall.py`, `python scripts/pipeline.py refresh`.
6. `python scripts/install_plugin.py` for the Obsidian panel (Study loop), then turn it on in Obsidian.

Tests: `python -m pytest` (no network, no AI; every location points at a throwaway folder, so tests never touch your
vault or OneDrive). Lint: `python -m ruff check .`. The golden tests (`tests/test_golden_refresh.py`) run the refresh
commands and the share export on a synthetic world and compare every output byte with `tests/golden/`; after an
intended output change, run them with `UPDATE_GOLDEN=1` and review the diff before committing.

Contributing: run `python scripts/check_personal.py --install-hook` once in your clone. Every commit is then checked
for personal data (student IDs, emails, your own patterns from `share.yaml`) and emojis, and a commit that changes
Python files must pass ruff and the tests.

## Where your data lives

This repo is only the code. Course content and marks never come here, so you can use it, change it and share it
without putting any course material on the internet.

```
 this repo (public)                  your vault (private, your machine)         the group's shared folder (OneDrive)
 code, prompts, tests, docs  ──────► notes, recall files, mocks, checks,  ────► readable by the friends you invite:
 config.example/                     marks, handbook, your config               recall files, mocks + solutions,
                                     (+ .env, state/ beside the code)           peer.py, class results
                                                 ▲                                         │
                                                 └──── class results ◄── _submissions/ ◄───┘ friends' practice marks
```

| Place | Who can see it | What it holds |
|---|---|---|
| **This repo** | anyone | the code, prompts, tests, generic docs and `config.example/`. No course content, no marks, no names. Each commit is checked for personal data |
| **Your vault** (an Obsidian folder on your machine) | you | everything that is yours: your notes, recall files, mocks, marking, error log, your real marks and your config (for example `_pipeline/config/`, set `PIPELINE_CONFIG` to it). Put it under git for history, but keep it private. Machine secrets and caches (`.env`, `.secrets/`, `state/`) stay beside the code, gitignored |
| **The shared folder** (OneDrive, or any synced folder you can share) | the friends you invite | the group's material: a cleaned export of your recall files, mocks with solutions and outlines, `peer.py` (with the `vault/` folder it imports), and the class results. Friends write only in `_submissions/`: their practice marks and error reports |

**Your own group: one person sets up a shared folder and invites their friends.** Nobody else can see it, and your
course content never touches the internet beyond the OneDrive accounts you chose to share with.
1. Set up this repo and your vault (above), then run `python scripts/share_vault.py --dry-run`. Then run it again
   without `--dry-run`. It writes the export into `SHARED/usyd-course-notes` in your OneDrive, or into `SHARE_PATH`
   from `.env`. The folder name doesn't matter: the tools find the folder by its `.peer_export` marker.
2. In OneDrive on the web, share that folder with your friends as **Can view**, and its `_submissions` subfolder as
   **Can edit**.
3. Each friend adds it to their own OneDrive ("Add shortcut to My files"). They need nothing but Python 3.10+: from
   that folder, `python peer.py record <UNIT> <mock>` sends their marks, `python peer.py results <UNIT> <mock>` shows
   the class results next to their own, and `python peer.py report ...` flags an error. `peer.py` finds the folder
   on each machine by itself.
4. Re-run `share_vault.py` after new material, and to turn new submissions into class results.

Several people can each run the full system on their own vault and export into the same shared folder, one unit or
session per folder (`<unit>/<year>-<session>/`).

**What never leaves your vault:**
- your real assessment marks (`results.xlsx`, Canvas);
- your own notes (OneNote exports and their transcriptions);
- your error log and individual attempts.

Practice marks reach the group only as class aggregates, and only from 5 attempts up. The export refuses to write if
a file still matches a personal-data pattern. Practice material only: never real exam questions or assessed work.

## Status

Working, but still a folder of scripts; the move to an installable package is planned in
[docs/REFACTOR_PLAN.md](docs/REFACTOR_PLAN.md). Some docs mention the owner's private planning files (BLUEPRINT,
LOGBOOK); those are private and not published.

Licence: MIT ([LICENSE](LICENSE)).
