# The AI batch, for Windows Task Scheduler: the same as `python scripts/pipeline.py nightly` on any system.
# Unit by unit in exam order: recall material, worked lecture examples, handwriting transcription, checks of your
# recall and practice attempts, exam intel. Mock exams are on request only (pipeline.py practice --unit X).
# A quota stop or a waiting hand-off ends the AI part: finished work is kept and the next run resumes. Pacing and
# links for whatever was made still run. The log: state\logs\nightly_<date>.log (UTF-8).
# OneNote: only the changed pages of attempt sections are exported here, so a recall page written tonight is marked
# tonight. Run scripts\export_onenote.py yourself when you want new lecture or tutorial ink picked up.
$py = if ($env:PIPELINE_PYTHON) { $env:PIPELINE_PYTHON } else { "$env:USERPROFILE\.conda\envs\pipeline_academic\python.exe" }
$env:PYTHONUNBUFFERED = "1"     # progress lines reach the log as they happen
$env:PYTHONIOENCODING = "utf-8"
Set-Location (Split-Path $PSScriptRoot -Parent)
& $py scripts\pipeline.py nightly
# 2 = stopped for now (quota or a hand-off): normal for a scheduled run, so the task doesn't show as failed
if ($LASTEXITCODE -eq 2) { exit 0 } else { exit $LASTEXITCODE }
