# Zero-token refresh: recompute marks, regenerate the study plan + calendar, add any new vault files.
# Run after a new mark lands, after editing config (confidence, busy shifts), after adding sources,
# or after adding shifts to your Google Calendar. The same as "Update my plan" in the Obsidian panel and
# `python scripts/pipeline.py refresh` on any system: with Google Calendar linked it reads your busy times first and
# pushes the new plan at the end; with Canvas set up it syncs Canvas (docs/USER_GUIDE.md).
$ErrorActionPreference = "Stop"
$py = if ($env:PIPELINE_PYTHON) { $env:PIPELINE_PYTHON } else { "$env:USERPROFILE\.conda\envs\pipeline_academic\python.exe" }
Set-Location (Split-Path $PSScriptRoot -Parent)
& $py scripts\pipeline.py refresh
$code = $LASTEXITCODE
# Handbook: only on request, per subject (build_handbook.py --unit X --pdf), never from here (rule since 2026-11-18)
& $py scripts\check_no_emoji.py | Select-Object -Last 1   # rule: no emojis anywhere (fix: check_no_emoji.py --fix)
& $py scripts\check_vault.py --brief                       # units on the folder standard (docs/VAULT_STANDARD.md); read-only
Write-Host "`nAI steps (only process new/changed files):"
Write-Host "  powershell -File scripts\nightly_ai.ps1    (or: python scripts\pipeline.py nightly)"
exit $code
