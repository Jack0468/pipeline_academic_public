# Study loop (Obsidian plugin)

One panel and three actions for pipeline_academic, inside Obsidian on your computer:

- **Update my plan:** your study blocks, vault pages and knowledge gaps. No AI, about a minute.
- **Check my attempts:** marks the recall and practice attempts you scanned since last time.
- **Practise my gaps:** a new practice paper for one unit, aimed at what you don't know yet. You get the paper first;
  the solutions open from inside it.

The panel shows, for each unit, the days to the exam and your gaps (gap, shaky, untested): click one to open the
gaps note. Below that are your next study blocks.

## Install (about 5 minutes)

1. Install the pipeline and Python as described in the main README. Then run
   `python scripts/pipeline.py doctor`: it lists anything still to set up.
2. Copy `manifest.json`, `main.js` and `styles.css` from a release into
   `<your vault>/.obsidian/plugins/study-loop/`.
3. In Obsidian: Settings, Community plugins, turn on **Study loop**.
4. In Study loop's settings, set **Pipeline folder** to where you put pipeline_academic. Leave **Python** empty
   unless you use a conda environment; then give the full path to its `python`.
5. Click the graduation cap in the left ribbon. The panel's "Get started" list shows anything left to fix, and
   "Check again" re-runs the checks.

Desktop only (Windows, macOS, Linux). On a phone, read the same notes in Obsidian as usual.

## What it does and doesn't do

It runs `scripts/pipeline.py` on your computer and shows the answer. It makes no network calls, stores no
passwords or keys (its settings are two folder paths), and never edits your notes itself: the pipeline writes its
own pages and never overwrites yours.

## Build from source

```
npm install
npm run build      # type-checks, then writes main.js
```

The design and the reasons for it are in [docs/FRONTEND_OPTIONS.md](../docs/FRONTEND_OPTIONS.md).
