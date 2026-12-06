# Changelog

What changed in each release, for the people using it. Dates are when the release was finished.

## 0.4.1 (2026-12-06)

**Fixed**
- The 0.4.0 release had no plugin files attached (its build stopped at the plugin tests), so installing the panel from
  the release failed: 0.4.1 attaches them.
- The plugin's tests run on Node 22 (the test command named a folder, which only newer Node accepts).
- Moving superseded copies aside failed on Windows when the temporary or user folder has a short 8.3 name (as on
  GitHub's Windows runners): paths are compared in their resolved form.

## 0.4.0 (2026-12-06)

**Added**
- The panel in four modes (semester planning, regular study, assignment help, exam season), a subject planner that
  reads your degree's public rules page, refresh buttons inside the marks page, two-gear assignment help and a quiz
  checker (docs/PLAN_MODES.md).
- Authorship and credit: `CITATION.cff` (GitHub's "Cite this repository"), `AUTHORS.md`, `NOTICE`,
  `docs/AUTHORSHIP.md`, author and project links in the package and plugin metadata, and `THIRD_PARTY_LICENSES.md`.
- Contributions need a Developer Certificate of Origin sign-off (`git commit -s`) and are credited in `AUTHORS.md`.
- **Quick setup** for students who have never used a terminal: double-click `Setup (Windows).cmd` (or
  `bash scripts/setup.sh`): it installs uv if needed (asking first), makes the Python environment, installs the
  core and runs `pipeline.py init`, a guided setup that writes `.env` (with a backup), offers the first unit and
  the panel, and runs the doctor. docs/SETUP.md leads with it; the manual steps follow.
- `add-unit` asks its questions in a terminal; GitHub issue forms with a privacy checkbox; the user guide covers
  the modes, assignments and quizzes.

**Changed**
- PyMuPDF (GNU AGPL-3.0) is now an optional extra, `.[pdf]`: everything except the printed handbook, notes sheet,
  book index and reference conversion works without it through pypdf, and those tools say how to add it.
- Assignment help follows each assignment's AI rule in both gears: hints (gear 1) also need `ai: allowed`.
- The shared folder's default name is `course-notes` (an existing `usyd-course-notes` share is still found).
- README and docs/PRIVACY_AND_AI.md describe assessed work by its AI rules (secure and open assessments).
- New users: the AI defaults to `handoff` (no key needed); no default outline page or Canvas address (set them
  in `init` or `.env`); `PIPELINE_EXTRA_ENV` unset means no extra key file; the core install has no AI SDK.

## 0.3.0 (2026-12-03)

After an engineering review, a learning-science and UX review, an adoption review and live trials with three AI
backends.

**Added**
- **Add a unit** in the panel (and `pipeline.py add-unit`): code, exam, what you may bring and the slides folder,
  with no config file to write.
- The panel's **Today** card (the block under way or next, with its steps), **Tonight's re-tests**, and **More...**:
  every tool in the panel (prepare new lectures, lecture examples, handwriting, word on the street, check inputs,
  the handbook and notes sheet, worked examples, sharing).
- Calendar reminders: one before the first block of each day, saying how to start, and one before the evening review.
- A rest day each week (Sunday by default, except just before an exam), and the week's planned hours on the plan.
- `pipeline.py nightly`, the AI batch on any system; `pipeline.py settings`, every setting in one list.
- The plugin as a GitHub release, downloaded by `install_plugin.py`: no Node.js needed.
- Docs: [SETUP.md](docs/SETUP.md) (the whole setup, step by step), [AGENTS.md](docs/AGENTS.md) (how each AI backend
  is called), [PRIVACY_AND_AI.md](docs/PRIVACY_AND_AI.md), CONTRIBUTING, SECURITY.

**Changed**
- **Update my plan** now also reads your Google Calendar busy times and pushes the new plan, as the Windows refresh
  script did; Canvas and outlines too, when set up. An optional step that fails is a warning, not a failed refresh.
- The default plan is three 90-minute blocks a day plus the evening review (it was four).
- Any university and any subject: unit codes of any shape; the prompts write for you (`PIPELINE_STUDENT`, or a unit's
  `student:` line) and stop assuming an electrical engineer at Sydney; the how-to page drops USyd-only details.
- Results say what happened: done, stopped (the AI's quota, or a hand-off waiting for your chat AI, with a button to
  open its folder) or failed (with the reason), from each command's exit code.
- `.env.example` lists every setting with what it does, and defaults to the free hand-off backend.
- Python is found in the project's own `.venv` or `pipeline_academic` conda environment.

**Fixed**
- A first refresh crashed on a new student's minimal setup (no results workbook, no study-plan file, optional fields
  left out).
- Python 3.10 and 3.11 couldn't run the code, though both were said to be supported.
- **Stop** left the AI agent running; opening the panel during a run showed an empty setup list.
- The Claude Code preset lost its prompt; a missing agent was retried for a minute and a half; a per-minute rate
  limit stopped a whole batch as if the day's quota were gone.
- Checking attempts on a fresh vault crashed, and dropped the wrong answers when the error log didn't exist yet.
- A replaced lecture could reuse an old hand-off reply; calendar files with local times crashed the panel; a page
  that isn't a unit outline crashed the outline step; agy renamed its models and every agy call failed.

**Security**
- The Google login location now follows `PIPELINE_SECRETS`, so a test or trial can never reach your real account.
- The share's scan blocks personal email addresses at the common providers, user folders on every system, any
  organisation's OneDrive folder name, and your university's student-ID shape (`student_id_patterns`).

## 0.2.0 (2026-11-27)

The scripts became one package (`src/pipeline_academic/`) with a single entry point, golden tests pinning every long
command before it was split, validated AI replies, any agent CLI or a hand-off as the AI backend, the Obsidian panel
(Study loop) with its installer, and the user guide.

## 0.1.0 (2026-11)

The exam-season scripts: recall material from slides, mock exams with checked solutions, marking scanned attempts,
the study plan and Google Calendar sync, knowledge gaps, the exam handbook, worked examples and the peer share.
