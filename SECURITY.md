# Security and privacy

## Reporting a problem

If you find a way the pipeline could expose someone's data (a personal detail that reaches the repository, the share
or an AI provider when it shouldn't, or a login that could leak), report it privately: on GitHub, **Security,
Report a vulnerability** for this repository. Please don't open a public issue for it, and never paste real personal
data, tokens or `.env` contents into an issue.

## What is sensitive, and where it lives

| What | Where | Committed? |
|---|---|---|
| AI keys and other secrets | `.env` beside the code | never (gitignored) |
| Your Google Calendar login | `.secrets/` beside the code, or `PIPELINE_SECRETS` | never (gitignored) |
| Your unit configs, and the patterns that name you | `config/` (or `PIPELINE_CONFIG`, for example in your vault) | never (gitignored) |
| Your notes, checks, marks | your Obsidian vault | not part of this repository |
| Caches and logs | `state/`, `out/` | never (gitignored) |

## What the project does about it

- Every commit is scanned for personal data (student IDs, email addresses, user folders, and your own patterns from
  `config/share.yaml`); the hook refuses a commit that matches (`python scripts/check_personal.py --install-hook`).
- The tests point every location, including the login folder, at a throwaway folder before anything is imported, and
  never use the network or a real AI.
- The run log records sizes and timings of AI calls, never the prompts or replies; `doctor` and `pipeline.py settings`
  report whether settings are set, never their values.
- The Obsidian plugin makes no network calls and stores no secrets; it runs the pipeline with arguments passed as a
  list, never through a shell, and can run only the tools on a fixed list.
- The share export refuses to write a file that still matches a personal-data pattern, and publishes practice marks
  only as class aggregates from 5 attempts up.
- An AI agent backend gets copies of a task's inputs in a temporary folder, with read-only tools (see
  [docs/AGENTS.md](docs/AGENTS.md) for what each one can see).
