---
name: Something went wrong
about: A command or the panel did something unexpected
labels: bug
---

**What you did** (the panel button or the command):

**What happened** (the panel's sentence, or the last lines of the command's output):

**What you expected:**

**Your setup:** operating system, Python version (`python --version`), the AI backend (`GEMINI_BACKEND`), and the
version (`pyproject.toml` or the plugin's settings).

**`doctor`:** the lines of `python scripts/pipeline.py doctor` that aren't ok.

Please don't paste your `.env`, your config files, your marks or any personal details: the doctor's lines and the
error message are enough. `state/logs/pipeline.log` has sizes and timings only, so its last lines are safe to share.
