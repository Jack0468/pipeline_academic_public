# pipeline_academic

**Turn your lecture slides into recall questions, check your handwritten attempts against those slides, and get a
study plan in your calendar that goes after what you don't know yet. Inside Obsidian.**

- **Practise from your own course, not a generic deck.** Every question cites the slide page it came from, and
  practice papers copy your real exam's format, with solutions checked by a second pass.
- **Know your gaps from evidence, not from how familiar a page feels.** Answer on paper, scan it, and each lecture is
  marked gap, shaky or solid from what you actually wrote.
- **A plan that fits your week.** Study blocks go around your classes, shifts and sleep, with a rest day, land in
  your calendar with a reminder that says how to start, and re-plan themselves when you miss a day.

Free to run: use a chat AI you already have (including your university's), an AI subscription, or a Gemini key.
Your notes and marks stay on your computer.

> **Get started in about 15 minutes:** download the code, double-click `Setup (Windows).cmd` (macOS and Linux:
> `bash scripts/setup.sh`) and answer its questions. [docs/SETUP.md](docs/SETUP.md) walks you through it, with a
> step-by-step manual setup if you prefer. No programming needed.

## A study day with it

1. The panel's **Today** card says what the next block is and how to do it: say, lecture 5 of Biology.
2. **Attempt first:** with your notes closed, answer that lecture's recall prompts on paper, then scan the page.
3. **Check my attempts:** each answer is checked against the slides, with the page to look at and the fix.
4. Fix the gaps with the slides open, then try the exam-style problems.
5. In the evening, **Tonight's re-tests** lists what to redo from memory.

When you're ready, **Practise my gaps** writes a full practice paper aimed at your weakest lectures, in your exam's
format.

## What's in the toolbox

| In the panel | What it does |
|---|---|
| **Update my plan** | your study plan and calendar, your vault pages, and what you know so far (no AI, about a minute) |
| **Check my attempts** | checks your scanned recall and practice attempts against the slides |
| **Practise my gaps** | a full practice paper aimed at your gap, shaky and untested lectures |
| **Add a unit** | a unit from its code, exam date and slides folder, no config file to write |
| **More...** | prepare new lectures (recall questions), lecture examples as problems, transcribe handwritten notes, word on the street about the exam, check what the pipeline reads, the exam handbook and notes sheet, worked examples by question type, sharing with classmates |

Everything is also a command (`python scripts/pipeline.py --help`), and [docs/USER_GUIDE.md](docs/USER_GUIDE.md)
explains every part.

## How it's built to help

**A closed feedback loop:** you attempt, the attempt is checked against the course's own material, you see exactly
what you don't know yet, and you practise that, on a plan that keeps a steady routine instead of cramming.

- **The attempt comes first, by hand.** The AI checks, explains and writes practice; it does not do the work, and
  as a tutor it gives hints only (`prompts/hint_tutor.md`).
- **Evidence over feeling.** What you know comes from your attempts, never from re-reading or from work done with AI.
- **A tutor between tutorials, not a replacement.** Pen and paper stay; time with real tutors goes further.
- **A sustainable routine.** Spread the load, keep a rest day, move peaks earlier rather than cram.

The research behind each feature: [docs/IDEAS_RESEARCH.md](docs/IDEAS_RESEARCH.md).

## Your data, the AI and your university

This repository is the code only. Your notes, recall files, checks, marks and settings live in your Obsidian vault
and in files beside the code that are never committed, and every commit to this project is scanned for personal
data. The AI sees only each task's own inputs (a lecture's slides, your scanned attempt), sent to the provider you
chose. **Study tools are for study; assessed work follows each assessment's own AI rules.** Never use it on secure assessments
(exams, supervised tests). On open assessments, assignment help and live quiz checks run only where the unit allows
AI, and full help writes an AI-use declaration. Details:
[docs/PRIVACY_AND_AI.md](docs/PRIVACY_AND_AI.md).

| Place | Who can see it | What it holds |
|---|---|---|
| **This repository** | anyone | the code, prompts, tests and docs. No course content, no marks, no names |
| **Your vault** (an Obsidian folder) | you | your notes, recall files, practice papers, checks, error log, your marks and your settings |
| **A shared folder** (optional) | the classmates you invite | practice material and class results only ([docs/SHARING.md](docs/SHARING.md)) |

## Documentation

- [docs/SETUP.md](docs/SETUP.md): setting up the whole system, step by step.
- [docs/USER_GUIDE.md](docs/USER_GUIDE.md): every part, the daily loop, troubleshooting, the command reference.
- [docs/AGENTS.md](docs/AGENTS.md): how each AI backend is called (a chat AI by hand, Claude Code, Codex, Gemini CLI,
  Antigravity, the Gemini API), and how they were tested.
- [docs/README.md](docs/README.md): all the documentation, by what you need.

## Status

Version 0.3.0. Used through a full exam season by its author, an engineering student at the University of Sydney,
and since reworked so other students, at other universities and in other subjects, can set it up by changing
settings rather than code. Nearly 400 tests (the Python engine on Python 3.10 and 3.12, and the Obsidian plugin)
run on every push. Windows is the most tested; the engine runs on macOS and Linux too.

Contributing, the tests and the design records: [CONTRIBUTING.md](CONTRIBUTING.md). Licence: MIT
([LICENSE](LICENSE)); third-party licences: [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

## Author and citation

Created and maintained by **Jack0468** (see [docs/AUTHORSHIP.md](docs/AUTHORSHIP.md) for how the project was designed and built, and [AUTHORS.md](AUTHORS.md) for acknowledgements).

To cite this project, use GitHub's **Cite this repository** button (which reads [CITATION.cff](CITATION.cff)), or cite it in plain text as:

> Jack0468 (2026). *pipeline_academic: a study system for university units* (Version 0.3.0) [Computer software]. https://github.com/Jack0468/pipeline_academic_public

If you build on it, please keep the [NOTICE](NOTICE) file and credit the original project.
