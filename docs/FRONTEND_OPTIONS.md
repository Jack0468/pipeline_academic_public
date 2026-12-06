# Front end: options and a recommendation

Status 2026-11-25: a proposal for the owner to decide, once the backend phases (REFACTOR_PLAN R1 and R4) are done.
Today the pipeline runs as Python scripts, `refresh.ps1` and `nightly_ai.ps1`, and everything it makes is Markdown in
an Obsidian vault. The spec asks "a GUI? a plugin for Obsidian?", and the idea notes ask "is this just a Claudian plugin
for Obsidian, or a skills library?"

## What a front end must do

1. **Run the loop in one action each:** refresh (plan, links, gaps), mark my new attempts, give me a new practice set
   on my gaps (the spec's "refresh button" for questions), build the notes sheet or handbook on request.
2. **Show where I stand:** the knowledge gaps, today's blocks, what was marked and what to re-test tonight.
3. **Keep the attempt on paper.** Nothing in the interface makes answering on screen easier than on paper.
4. **Stay private and local.** No server; the vault and config stay on the student's machine.
5. **Install for a classmate in minutes**, on Windows and macOS, with clear errors.
6. **Be cheap to maintain** by one student, with tests.

## The options

| Option | For | Against |
|---|---|---|
| **A. Obsidian plugin** (desktop, TypeScript, calls the Python command) | Where the student already reads everything; buttons and a side panel next to the notes; links into recall files and slides work at once; mobile still reads the same Markdown | A plugin may run local programs only as a desktop-only plugin (`isDesktopOnly`), and it needs Python installed; a second language (TypeScript) to maintain |
| **B. Terminal interface** (Python, e.g. Textual) | One language; quick to build on the R4 commands; works over SSH | Students outside engineering won't use a terminal; it duplicates what Obsidian already displays |
| **C. Standalone app** (desktop or local web: Tauri, Electron, or FastAPI with htmx) | Full control of the interface; could be a polished product | Rebuilds note viewing that Obsidian already does; packaging and updates for every OS; the plan's non-goal "no web app"; most maintenance by far |
| **D. Agent and skills** (Claude Code or Claudian in Obsidian, with the commands as skills) | Already works today; natural-language control ("make me a mock on my gaps"); no interface code | Needs an AI subscription and an agent for every action; costs tokens for things that are deterministic; hard for a classmate to set up |

## Recommendation

**One engine, two thin doors: a command line underneath (R4), and an Obsidian desktop plugin as the everyday
interface (A).**
- The Python package stays the only place with logic: `python -m pipeline_academic <command>`, each command able to
  answer in JSON (`--json`).
- The plugin is small. It offers commands and ribbon buttons for refresh, mark, new practice set and build sheet, and a
  panel showing the knowledge gaps, today's blocks and tonight's re-tests, read from the notes the pipeline already
  writes. It runs the command, shows progress and links the results.
- Agents (D) use the same commands as skills, so Claude, Claudian or a later ChatGPT Edu hand-off never duplicate the
  logic. The interface is not tied to any one AI.
- A terminal interface (B) only if someone asks for it. A standalone app (C) only if the plugin turns out not to be
  enough, and the engine and its JSON output would make either one cheap later.

Why: the feedback loop happens in the vault (attempt, check, gaps, practice), so the controls belong there. It is the
smallest amount of new code that makes the system usable by someone who is not its author.

## Design of the plugin (decided 2026-11-25, after research)

What the research says about who will use it:
- **Setup is what stops students.** Study tools lose people at setup: making the cards took longer than studying
  with them, and the tools that spread are the ones that ask for a test date and build the plan themselves.
- **Uptake is uneven even where a tool is known to help.** In one medical school cohort, a third of students never
  used Anki for any exam.
- **Automation can make learners passive.** AI study tools work better when they stay editable and transparent and
  prompt reflection.

So the bar is minutes to a first result, with no terminal, for an engineer and a nursing student alike, and with the
student's own attempt always at the centre.

1. **First run is a checklist, not a manual.** The plugin finds Python itself (the `py` launcher, `python3`, or a path
   in its settings) and opens a "Get started" view that runs `pipeline.py doctor`. Each check shows a plain-words fix
   and a "Check again" button. Nothing else asks for setup.
2. **Three actions, in the student's words:**
   - "Update my plan" runs `refresh` and needs no AI.
   - "Check my attempts" runs `mark`.
   - "Practise my gaps" runs `practice`, after picking a unit.

   The notes sheet and handbook sit under "More", because they are for a few weeks of the year. There is no
   pipeline jargon (manifest, backend, glob) in the interface.
3. **One panel in the right sidebar.** Each unit gets a card: days to the exam, its gaps as labelled chips (gap,
   shaky, untested, never colour alone) that open the gap note, and the next study blocks. It is read from
   `status --json`, and it updates after every action.
4. **Long actions never block.** A notice says what is running, a log shows progress line by line, a "Stop" button
   ends it, and a quota stop is explained in words ("AI quota used up for today: try again after ...").
5. **Transparent and editable.** Every action ends with links to the notes it wrote. The pipeline never overwrites the
   student's notes, so they keep editing, ticking and correcting as now.
6. **Attempt first.** "Practise my gaps" opens the paper only. The solutions open only from inside the paper.
7. **Obsidian's conventions.** Sentence case, every action in the command palette, no default hotkeys, theme colours
   only (CSS variables), and keyboard reachable.
8. **Private and local.** The plugin makes no network calls of its own and stores no secrets: its settings are the
   Python path and the pipeline folder. AI calls happen only inside the pipeline, as today.
9. **Desktop only** (`isDesktopOnly`). On a phone the same notes are read in Obsidian as usual.
10. **Any discipline.** The words are unit, lecture, attempt, practice, gap. Nothing assumes circuits or code; later, a
    unit's `discipline:` field can change examples and prompts, never the interface.

## Steps (after R1 and R4)

1. Done (2026-11-25): `scripts/pipeline.py` with `doctor`, `status`, `refresh`, `mark` and `practice`, each with
   `--json`. It moves into the package in R1.
2. A plugin prototype for the owner: the actions and the gap panel; desktop only. Source in `obsidian-plugin/`
   (2026-11-25), to be built and tried after the exam.
3. A classmate tries it on one unit (setup time, errors, whether the panel changes what they practise).
4. Decide on mobile (read-only is likely enough) and on a classmate installer (Python plus the plugin from a release
   zip, or a community-plugin listing).

## Sources

- Obsidian, mobile development and plugin submission requirements (`isDesktopOnly` for Node and Electron APIs):
  https://docs.obsidian.md/Plugins/Getting+started/Mobile+development,
  https://docs.obsidian.md/Plugins/Releasing/Submission+requirements+for+plugins
- Ink plugins for handwriting in Obsidian: https://community.obsidian.md/plugins/ink,
  https://community.obsidian.md/plugins/ink-notes
