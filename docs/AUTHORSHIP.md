# Authorship and how this was built

`pipeline_academic` and its Obsidian plugin, Study loop, were created and are maintained by **Jack0468** ([repository](https://github.com/Jack0468/pipeline_academic_public)).

## What the author built and decided

Jack0468 designed and directed the entire system:

- **The study method:** handwritten attempt first, checked against the student's own slides, re-tests on gaps, gap-targeted practice papers, and rolling study plans built around a real week.
- **The system design:** the architecture, requirements, data formats, local-first privacy model, and academic-integrity rules (including per-assessment AI gates and declarations).
- **The design documents:** [docs/ARCHITECTURE.md](ARCHITECTURE.md), [docs/PLAN_MODES.md](PLAN_MODES.md), [docs/REFACTOR_PLAN.md](REFACTOR_PLAN.md), [docs/IDEAS_RESEARCH.md](IDEAS_RESEARCH.md), and [docs/VAULT_STANDARD.md](VAULT_STANDARD.md).
- **Direction, review and testing:** Jack0468 directed every change, reviewed the output, corrected it where needed, and tested the system in live study and with the automated test suite before merging.

## How AI coding tools were used

Code in this repository was written with AI coding tools working under Jack0468's direction:

- **Anthropic Claude** (through Claude Code): used across much of the implementation; those commits carry a `Co-Authored-By` trailer.
- **Google Gemini models** (through the Antigravity CLI): used for some first drafts.

Every AI-drafted change was reviewed, corrected where needed, and tested before it was merged. The `Co-Authored-By` trailers are an honest record of which tool assisted on a commit, not a transfer of authorship. They show how the code was drafted; the product design, specifications, architectural choices and verification are Jack0468's.

## Where the record lives

The development record is kept in four places:

- **Design documents** in `docs/`, recording why each part exists and how decisions were made.
- **Git history** in this repository, from 2026-11-20.
- **Earlier private repositories** held and archived by Jack0468, covering development before the public repository opened on 2026-11-20.
- **Versions** recorded in [CHANGELOG.md](../CHANGELOG.md) and, once published, as tagged GitHub releases.

## How to credit this project

If you use, fork, adapt or build on `pipeline_academic` or Study loop:

- Keep the [LICENSE](../LICENSE) file and, as a courtesy, the [NOTICE](../NOTICE) file with your copy.
- Cite the project using [CITATION.cff](../CITATION.cff) (also available through GitHub's "Cite this repository" button).
- Link back to the original repository: https://github.com/Jack0468/pipeline_academic_public.

## Using it in your own work

This project is licensed under the MIT License (see [LICENSE](../LICENSE)). You may use, copy, modify and distribute the code under that licence, provided you keep the copyright and permission notice. If you build on it for a class, study group, research project or derivative tool, please credit Jack0468 clearly and do not present the original work as your own.

Course materials (lecture slides, tutorial sheets and past papers) belong to universities and lecturers and are never part of this repository. Each user's notes, marks and study records stay in their own Obsidian vault.
