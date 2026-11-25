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

## Steps (after R1 and R4)

1. The command line, with a JSON answer for `status`, `refresh`, `mark` and `practice`.
2. A plugin prototype for the owner: the four commands and the gap panel; desktop only.
3. A classmate tries it on one unit (setup time, errors, whether the panel changes what they practise).
4. Decide on mobile (read-only is likely enough) and on a classmate installer (Python plus the plugin from a release
   zip, or a community-plugin listing).

## Sources

- Obsidian, mobile development and plugin submission requirements (`isDesktopOnly` for Node and Electron APIs):
  https://docs.obsidian.md/Plugins/Getting+started/Mobile+development,
  https://docs.obsidian.md/Plugins/Releasing/Submission+requirements+for+plugins
- Ink plugins for handwriting in Obsidian: https://community.obsidian.md/plugins/ink,
  https://community.obsidian.md/plugins/ink-notes
