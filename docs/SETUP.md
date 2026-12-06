# Setting up the whole system

From nothing to your first checked attempt, step by step. About **15 minutes** with the guided quick setup below, or
about **40 minutes** by hand (plus about 15 if you build the plugin yourself and 30 more if you link Google Calendar,
which is optional). Windows, macOS and Linux; the Obsidian panel needs Obsidian's desktop app.

What you end up with: an Obsidian vault with a page per unit, recall questions made from your own slides, a study
plan in your calendar with a reminder before each day's first block, and a panel that checks your handwritten
attempts against the slides and tells you what to study next.

Jump to: [Quick setup (about 15 minutes)](#quick-setup-about-15-minutes) | [Manual setup](#manual-setup)

## Quick setup (about 15 minutes)

**What you need:**
- A Windows, macOS or Linux computer.
- **Obsidian** installed (desktop app, from obsidian.md) with a vault open. If you are new to Obsidian, open it and
  choose **Create new vault**. If you already have one, use it: the system adds its own `units/` and `00_dashboard/`
  folders and never changes your own notes.
- **A folder for your coursework**, with one subfolder per unit for its lecture slides (PDFs). Any folder works; a
  synced folder (OneDrive, Google Drive or Dropbox) lets you scan attempts from your phone straight into it.

**Steps:**

1. **Get the code.** On the project's GitHub page, click the green **Code** button, then **Download ZIP**. On Windows,
   right-click the ZIP file and click **Extract All** (on macOS, double-click it; on Linux, extract it with your file
   manager). Keep the extracted folder somewhere outside your Obsidian vault, for example `Documents/pipeline_academic`.
2. **Run the setup.**
   - **Windows:** open the code folder and double-click `Setup (Windows).cmd`. If Windows SmartScreen warns you, click
     **More info**, then **Run anyway**. It asks before installing `uv`, creates the Python environment, installs the
     core packages, and starts the guided setup.
   - **macOS and Linux:** open a terminal in the code folder and run `bash scripts/setup.sh`. It installs `uv` if
     needed (asking first), creates the Python environment, installs the core packages, and starts the guided setup.
3. **Answer the questions.** The guided setup (`pipeline.py init`) asks for your Obsidian vault folder, your coursework
   folder, your time zone (default `Australia/Sydney`), your AI choice (`handoff` by default: free, you paste each task
   into any chat AI), and optional unit outline URL and Canvas address. It writes `.env` (keeping a `.env.bak` copy if
   one exists), offers to add your first unit and install the Obsidian panel from the latest GitHub release (no Node.js
   needed), and runs the `doctor` check. You can re-run it any time to change your answers.
4. **Turn on the plugin in Obsidian.** Open your vault in Obsidian, go to **Settings**, **Community plugins**, turn off
   **Restricted mode** (**Turn on community plugins**), and enable **Study loop** under Installed plugins.
5. **Update your plan.** Click the graduation cap in the left ribbon to open the panel, then click **Update my plan**.
   It builds your vault pages and study plan in about a minute, with no AI. (If you skipped adding a unit in step 3,
   click **Add a unit** first.)

**What next:** make your first recall notes ([9. Your first recall questions](#9-your-first-recall-questions)), then
try one study block ([10. Your first loop](#10-your-first-loop)). When you want the plan in your calendar or extras
such as Canvas and nightly runs, see [8. Your study plan and calendar](#8-your-study-plan-and-calendar) and
[11. Optional extras](#11-optional-extras).

Prefer to do it by hand, or something went wrong? Manual setup below.

## Manual setup

| Step | Time | You need |
|---|---|---|
| [Quick setup (about 15 minutes)](#quick-setup-about-15-minutes) | 15 min | Windows, macOS or Linux; Obsidian with a vault; coursework folder |
| [1. Get the code](#1-get-the-code) | 3 min | |
| [2. Python and the packages](#2-python-and-the-packages) | 5-10 min | |
| [3. Your folders](#3-your-folders) | 5 min | Obsidian, a folder with your slides |
| [4. Your settings (.env)](#4-your-settings-env) | 5 min | |
| [5. Choose your AI](#5-choose-your-ai) | 0-10 min | a chat AI, or an AI subscription, or a Gemini key |
| [6. The Obsidian panel](#6-the-obsidian-panel) | 5 min | |
| [7. Add your units](#7-add-your-units) | 2 min per unit | each exam's date, length and rules |
| [8. Your study plan and calendar](#8-your-study-plan-and-calendar) | 5 min | |
| [9. Your first recall questions](#9-your-first-recall-questions) | 5 min, then the AI works | |
| [10. Your first loop](#10-your-first-loop) | one study block | paper, a pen, a phone to scan with |
| [11. Optional extras](#11-optional-extras) | | Canvas, a nightly run, sharing, marks |

Stuck at any point: run `.venv\Scripts\python scripts/pipeline.py doctor` (Windows) or
`.venv/bin/python scripts/pipeline.py doctor` (macOS and Linux). It lists what is missing, each with its fix, and the
panel shows the same list. [USER_GUIDE.md](USER_GUIDE.md) explains every part in more depth.

## 1. Get the code

On the project's GitHub page, click the green **Code** button, then **Download ZIP**. Right-click the ZIP file and
click **Extract All** (on macOS, double-click it; on Linux, extract it with your file manager), and put the folder
somewhere you'll keep it (not inside your vault), for example `Documents/pipeline_academic`. With git:
`git clone <the repository's URL>`.

This folder is the code only. Your notes, marks and settings never go into it (they live in your vault and in
gitignored files), so you can update the code at any time.

## 2. Python and the packages

You need Python 3.10 or newer. Pick one way:

**uv (simplest; it fetches Python for you).** Install uv: on Windows, in PowerShell,
`powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"` (then close and re-open the
terminal so `uv` is found); on macOS or Linux, `curl -LsSf https://astral.sh/uv/install.sh | sh`. Then open a terminal
in the code folder (on Windows, right-click inside the folder and pick **Open in Terminal**) and run:

```
uv venv --python 3.12
uv pip install -e .
```

The core install has no AI SDK and no PyMuPDF, which is enough for the daily plan, `handoff` and agent-CLI backends.
Install only the extras you need (keep the quotes in PowerShell and zsh): `uv pip install -e ".[ai]"` (Gemini API),
`.[google]` (Google Calendar), `.[canvas]` (Canvas and unit outlines), `.[pdf]` (printed handbook and notes sheet;
PyMuPDF, AGPL-3.0), or combine them, for example `uv pip install -e ".[ai,google,canvas]"`.

The panel finds this `.venv` by itself. Run the commands below with `.venv\Scripts\python` on Windows or
`.venv/bin/python` on macOS and Linux (using the `.venv` path avoids activating the environment or hitting Windows'
Microsoft Store prompt for `python`).

**conda.** `conda env create -f environment.yml`, then `conda activate pipeline_academic`. The panel finds a conda
environment called `pipeline_academic` by itself.

Check: `.venv\Scripts\python scripts/pipeline.py doctor` (Windows) or `.venv/bin/python scripts/pipeline.py doctor`
(macOS and Linux) should now say the packages are ready (the rest comes next).

## 3. Your folders

You need two folders:

- **Your Obsidian vault.** Open Obsidian, **Create new vault**, and give it a name (for example `study`). If you
  already use Obsidian, your existing vault works: the pipeline adds its pages in folders of their own (`units/`,
  `00_dashboard/`) and never changes your own notes.
- **Your coursework folder**, with one subfolder per unit for its slides, tutorials and your scans. Any folder works,
  synced (OneDrive, Google Drive, Dropbox) or not; a synced one lets you scan with your phone straight into it. For
  example:

```
uni/
  BIOL1007/
    Lectures/           the lecture slides (PDFs; subfolders are fine)
    summary_recall/     your scanned recall attempts (made for you)
  CHEM1011/
    ...
```

## 4. Your settings (.env)

**Guided setup (recommended):** run `.venv\Scripts\python scripts/pipeline.py init` (Windows) or
`.venv/bin/python scripts/pipeline.py init` (macOS and Linux). It asks for your vault folder, coursework folder, time
zone, AI choice (`handoff` by default: free, paste each task into any chat AI), and optional unit outline URL and
Canvas address. It writes `.env` for you (keeping a `.env.bak` copy if one exists), offers to add your first unit and
install the panel, and runs the `doctor`. Re-run it any time to change your answers.

**By hand:** copy `.env.example` to `.env` in the code folder and fill in:

```
VAULT_PATH=C:/Users/<you>/Documents/study           # your vault
ONEDRIVE_COURSEWORK=C:/Users/<you>/OneDrive/uni     # your coursework folder
GEMINI_BACKEND=handoff                            # your AI: step 5
```

On Windows, watch out for the Notepad trap: if you save `.env` from Notepad, change **Save as type** to **All files**
so Notepad does not silently save it as `.env.txt`. File Explorer hides file extensions by default (turn on
**View, Show, File name extensions** to check), and older versions of Explorer won't name a file `.env`;
`pipeline.py init` avoids both.

Every other setting is optional; `.env.example` says what each one does and its default, and
`.venv\Scripts\python scripts/pipeline.py settings` (macOS and Linux: `.venv/bin/python scripts/pipeline.py settings`)
lists them all. Your unit configs go in `config/` in the code folder by default; to keep them with your vault (backed
up with it), also set `PIPELINE_CONFIG=<your vault>/_pipeline/config`.

Your university: the time zone defaults to `Australia/Sydney`, and there is no default unit outline page or Canvas
address. Set `PIPELINE_TIMEZONE` if you are outside Sydney (for example `Australia/Melbourne`, `Europe/London`), and
set `UNIT_OUTLINE_URL` or `CANVAS_BASE` in `pipeline.py init` or `.env` if you want unit outlines or Canvas sync. To
have questions pitched at you, set `PIPELINE_STUDENT`, for example
`PIPELINE_STUDENT=a second-year nursing student at Monash University`.

## 5. Choose your AI

The AI writes recall questions from your slides, checks your attempts and writes practice papers. Pick what you have:

| `GEMINI_BACKEND` | You need | Good for |
|---|---|---|
| `handoff` | any chat AI (ChatGPT, Gemini, Claude, Copilot) | starting today at no cost. Each task becomes a folder: you upload its files and paste its prompt into your chat, then save the answer as `reply.md` there |
| `command` | an agent program: Claude Code, Codex or Gemini CLI (`AI_AGENT=claude`, `codex` or `gemini`) | a subscription you already have; runs by itself |
| `agy` | Google's Antigravity CLI on a Google AI Pro subscription | many lectures at once (about 1,500 calls a day) |
| `api` | a Gemini API key (`GEMINI_API_KEY`) and the `.[ai]` extra | small units: the free tier allows about 20 calls a day |

How each one is called, what it sees and how it was tested: [AGENTS.md](AGENTS.md). What leaves your machine with
each: [PRIVACY_AND_AI.md](PRIVACY_AND_AI.md). You can change your mind at any time by changing this one line.

## 6. The Obsidian panel

In the code folder:

```
Windows:        .venv\Scripts\python scripts/install_plugin.py
macOS / Linux:  .venv/bin/python scripts/install_plugin.py
```

It puts the Study loop plugin into your vault and fills in its settings. It uses a local build if you made one;
otherwise it downloads the latest GitHub release, so no Node.js is needed when a release exists. If it says there is no
release to download, build it yourself: install Node.js (nodejs.org), then `cd obsidian-plugin`, `npm install`,
`npm run build`, and run the command again.

In Obsidian: **Settings, Community plugins**, turn off **Restricted mode** (**Turn on community plugins**), then switch
on **Study loop** under Installed plugins. Click the graduation cap in the left ribbon: the panel opens. Until you add
a unit, it shows the **Get started** list.

## 7. Add your units

In the panel, **Add a unit**, or in a terminal run `.venv\Scripts\python scripts/pipeline.py add-unit` (Windows) or
`.venv/bin/python scripts/pipeline.py add-unit` (macOS and Linux): with no options it asks its questions in the
terminal (add `--help` to see the flags). For each unit:

- its code and name, as on your timetable;
- when the final exam starts, its writing time and reading time (change them later if they move);
- what you may bring: nothing, anything (open book), or your own notes sheets;
- the folder with its lecture slides (from step 3);
- optionally what you study, so the questions are pitched at you.

It writes the unit's config (`config/units/<session>_<code>.yaml`) and updates your plan. You can edit the file
later; `config.example/units/` shows every field (marks, Canvas, OneNote, the exam's format and scope).

## 8. Your study plan and calendar

**Update my plan** (or `.venv\Scripts\python scripts/pipeline.py refresh` on Windows,
`.venv/bin/python scripts/pipeline.py refresh` on macOS and Linux) makes your vault pages and spreads study blocks from
now to your last exam: three 90-minute blocks a day plus a short evening review, Sundays off except just before an
exam, around your sleep. Change any of it in `config/study_plan.yaml` (copy `config.example/study_plan.yaml` there
first).

The plan is a calendar file, `out/calendar/study_plan.ics` in the code folder, with a reminder 10 minutes before
each day's first block (it says how to start) and 5 minutes before the evening review. To see it in your calendar:

- **Import it** into Google Calendar (Settings, Import and export), Outlook (open the file) or Apple Calendar (File,
  Import). Import it into a calendar of its own, so you can delete and re-import it after the plan changes; or
- **Link Google Calendar** ([GCAL_SETUP.md](GCAL_SETUP.md), about 30 minutes once; needs the `.[google]` extra): then
  every Update my plan also reads your busy times, so blocks go around your classes and shifts, and pushes the new plan
  by itself.

## 9. Your first recall questions

In the panel, **More..., Prepare new lectures**, and pick the unit. The AI reads each lecture's slides and writes a
recall note: free-recall prompts, exam-style problems with answers you open only after trying, traps, and the slide
page for each. With `handoff`, the panel shows **Open the hand-off folder** for each task; with the others it runs by
itself (a few minutes per lecture). The notes appear under `units/<unit>/recall/` in your vault.

## 10. Your first loop

The panel's **Today** card says what the next block is and its steps. A coverage block, the most common:

1. **Blurt (5 min).** Notes closed. On paper, answer the lecture's free-recall prompts, numbered like them.
2. **Scan it** to the unit's `summary_recall/` folder as `recall_L3.pdf` (the lecture's label: L1, L2 ...). A phone
   scanning app that saves to your synced coursework folder does this in a few seconds.
3. **Check it:** **Check my attempts**. The check lands in your vault with each prompt's verdict, the slide page,
   the fix and tonight's re-tests; the lecture's chip in the panel turns gap, shaky or solid.
4. **Fix the gaps** with the slides open, then do the note's exam-style problems.
5. **Tonight**, the panel's **Tonight's re-tests** card lists what to redo in the evening review.

That is the whole loop: attempt first, check against your own slides, practise what is shaky. **Practise my gaps**
writes a full practice paper aimed at your gap lectures when you're ready.

## 11. Optional extras

- **Canvas:** install the `.[canvas]` extra, then set `CANVAS_TOKEN` (Canvas, Account, Settings, New access token) and
  `CANVAS_BASE`; Update my plan then also brings in marks, feedback, announcements and new slides.
- **A nightly run:** `.venv\Scripts\python scripts/pipeline.py nightly` (Windows) or
  `.venv/bin/python scripts/pipeline.py nightly` (macOS and Linux) makes recall notes for new slides and checks new
  scans, and stops cleanly when the AI's quota runs out (the next run resumes). Schedule it: Windows Task Scheduler
  with `scripts/nightly_ai.ps1`; macOS or Linux, a cron line such as
  `0 2 * * * cd ~/pipeline_academic && .venv/bin/python scripts/pipeline.py nightly`.
- **Your marks:** with a results workbook (`config/targets.yaml`), the plan gives more time where an exam mark
  matters most; without one, every unit gets the same weight.
- **Sharing with classmates:** [SHARING.md](SHARING.md).
- **The exam room:** More... has the handbook (open-book exams), the notes sheet (restricted exams) and worked
  examples by question type. Printing the PDF handbook or notes sheet needs the `.[pdf]` extra (PyMuPDF, AGPL-3.0).

When something goes wrong, the panel says what happened in a sentence; `state/logs/pipeline.log` has the details
(sizes and times, never your text), and [USER_GUIDE.md](USER_GUIDE.md) section 14 lists the usual fixes.
