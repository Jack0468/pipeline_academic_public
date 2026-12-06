# Contributing

Thanks for helping. This file is for changing the code; setting the system up for your own study is
[docs/SETUP.md](docs/SETUP.md).

## Set up for development

```
uv venv --python 3.12            # or: conda env create -f environment.yml
uv pip install -e ".[dev]"
python scripts/check_personal.py --install-hook
cd obsidian-plugin && npm install
```

The hook runs on every commit: it refuses personal data (student IDs, emails, user folders, and your own patterns
from `config/share.yaml`) and emojis, and when Python files change, a commit must pass ruff and the tests.

## Tests

| Command | What it runs |
|---|---|
| `python -m pytest` | the Python suite: no network, no AI, and every location points at a throwaway folder, so it never touches your vault, OneDrive or Google account |
| `PIPELINE_SLOW_TESTS=1 python -m pytest tests/test_handbook_pdf.py` | the handbook PDF built for real with pandoc and xelatex (about a minute) |
| `python -m ruff check .` | lint: line length 120, Python 3.10 syntax, no ignored known issues |
| `cd obsidian-plugin && npm test` | the plugin's tests (the runner, Stop ending the whole run, the panel's wording) |
| `npm run build` (in `obsidian-plugin/`) | type-checks and builds `main.js` |

**Golden tests** (`tests/test_golden_*.py` and the other tests that compare with `tests/golden/`) run whole commands
on a synthetic world and compare every output byte. After an intended output change, re-record them with
`UPDATE_GOLDEN=1 python -m pytest <the test>` and read the diff before committing: the diff is the review.

CI runs all of this on every push: Windows on Python 3.10 and 3.12, the suite without the Windows-only golden
snapshots on Ubuntu and macOS, and the plugin.

## How changes are made here

- **Pin, then change.** Before restructuring code without a test, write one that records what it does now (a golden
  or characterisation test), then change it in a separate commit and show the pin still passes.
- **One concern per commit**, with a message that says why: what was wrong or missing, and what is different now. A
  behaviour change and a pure move don't share a commit.
- **Topic branches** (`fix/...`, `feat/...`, `docs/...`, `ci/...`) merged with `--no-ff` into the working branch.
- **Small functions**: none over about 60 lines outside rendering templates.
- **Every setting is declared** in `src/pipeline_academic/settings.py` (REGISTRY); `.env.example` is generated from it
  (`python scripts/pipeline.py settings --env-example > .env.example`), and a test fails if they differ.
- **AI replies are validated** (`src/pipeline_academic/ai/tasks.py`): a task's reply is checked against its format
  and asked for once more when it is malformed. Tests use fake models and fake agent programs, never the real AI.
- **Commands say how they ended**: exit 0 done, 1 failed, 2 stopped (quota or a waiting hand-off), so the panel can
  tell the student the truth (`src/pipeline_academic/outcome.py`).

## Contributions, sign-off and credit

- **Licence (inbound = outbound):** By submitting a pull request, you agree that your contribution is licensed under this project's MIT License ([LICENSE](LICENSE)).
- **Commit sign-off (DCO):** Every commit must include a Developer Certificate of Origin sign-off (`git commit -s`, see https://developercertificate.org/). Signing off certifies that you wrote the contribution, or have the right to submit it under the project's open-source licence.
- **AI-assisted contributions:** Contributions drafted with AI coding tools are welcome if you disclose the tools used in the pull request, and you have reviewed and tested the code yourself; you remain responsible for what you submit.
- **Credit:** Contributors whose pull requests are merged are listed in [AUTHORS.md](AUTHORS.md) by their GitHub handle (or the name in their sign-off).
- **No personal data or course materials:** Never include personal data (names, student IDs, emails, marks) or university course materials (lecture slides, tutorial sheets, past papers, assignment briefs) in commits, tests or examples.

## House rules

- No emojis or pictographic symbols anywhere: code, comments, output, docs, commit messages. Use words.
- No personal data in the repository: no names, student IDs, marks or course content. Examples use made-up units
  (`ABCD1234`, `BIOL1007`) and placeholders (`C:/Users/<you>/...`).
- Plain, specific wording in what students read: say what happened and what to do next.

## Your university

Most of what differs between universities is a setting (`python scripts/pipeline.py settings` lists them): the time
zone, the unit outline page, Canvas, the unit-code pattern, the student-ID pattern for the share. If something at
your university still needs a code change, open an issue with the "Set up at my university" template.

## Releasing

1. Set the same version in `pyproject.toml`, `obsidian-plugin/manifest.json` and `obsidian-plugin/package.json`, and
   add it to `obsidian-plugin/versions.json` with the minimum Obsidian version (a test checks they agree).
2. Add the release to [CHANGELOG.md](CHANGELOG.md).
3. Tag it and push the tag: `git tag v0.3.0 && git push origin v0.3.0`. The release workflow builds and tests the
   plugin, checks the tag against the manifest, and attaches `main.js`, `manifest.json` and `styles.css` to the
   GitHub release, where `install_plugin.py` finds them.

## Design records

[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (the parts and where every file goes),
[docs/REFACTOR_PLAN.md](docs/REFACTOR_PLAN.md) (how the code got its shape, and what was deferred and why),
[docs/FRONTEND_OPTIONS.md](docs/FRONTEND_OPTIONS.md) (why an Obsidian plugin over one engine),
[docs/IDEAS_RESEARCH.md](docs/IDEAS_RESEARCH.md) (the research behind each feature, and the roadmap).
