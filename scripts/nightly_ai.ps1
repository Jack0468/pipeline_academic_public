# AI batch. On the free tier this does ~20 requests/day/model (resets ~19:00 Sydney); with billing
# enabled (Tier 1) it runs everything in one go.
# Unit by unit in exam order: recall material, handwriting transcription, then checks of your
# handwritten recall attempts (summary_recall/recall_L<n>.pdf).
# Stops at the daily cap; finished work is cached, so just run it again tomorrow.
# OneNote: only the changed pages of attempt sections are exported here (export_onenote.py --attempts-only, no AI),
# so a recall page written tonight is marked tonight. Whole sections are NOT exported here: re-exporting an edited
# section re-transcribes all of it (BLUEPRINT N: page-level transcription). Run scripts\export_onenote.py yourself
# when you want new lecture or tutorial ink picked up.
$py = if ($env:PIPELINE_PYTHON) { $env:PIPELINE_PYTHON } else { "$env:USERPROFILE\.conda\envs\pipeline_academic\python.exe" }
$env:PYTHONUNBUFFERED = "1"     # progress lines reach the log as they happen
$env:PYTHONIOENCODING = "utf-8"
Set-Location (Split-Path $PSScriptRoot -Parent)
New-Item -ItemType Directory -Force "state\logs" | Out-Null
$log = [IO.Path]::GetFullPath("state\logs\nightly_$(Get-Date -Format yyyy-MM-dd).log")
$utf8 = New-Object System.Text.UTF8Encoding($false)

# Every line goes to the screen (and on down the pipeline) and to the log, as UTF-8. (Tee-Object in Windows
# PowerShell 5.1 writes UTF-16 and has no -Encoding, which mixed encodings in one log.)
function Add-Log {
    param([Parameter(ValueFromPipeline = $true)] $Line)
    process {
        $s = "$Line"
        [IO.File]::AppendAllText($log, $s + [Environment]::NewLine, $utf8)
        $s
    }
}

& $py scripts\export_onenote.py --attempts-only 2>&1 | Add-Log   # changed attempt pages only
# Units whose exam is still to come (sat units are frozen), from the same status the Obsidian panel reads
$status = (& $py scripts\pipeline.py status --json | Select-Object -Last 1) | ConvertFrom-Json
$units = @($status.units | Where-Object { -not $_.sat } | ForEach-Object { $_.code })
foreach ($u in $units) {
    foreach ($script in "gen_recall.py", "lecture_examples.py", "extract_handwriting.py", "grade_recall.py", "grade_practice.py", "ingest_intel.py") {   # mock exams: on request only (gen_practice_exam.py)
        $out = & $py "scripts\$script" --unit $u 2>&1 | Add-Log
        if ($out -match "STOPPED") { "Daily cap reached (or a hand-off is waiting); resuming next run." | Add-Log; exit 0 }
    }
}
& $py scripts\pace_recall.py 2>&1 | Add-Log   # times on new recall files
& $py scripts\link_slides.py 2>&1 | Add-Log   # make new recall files' "p. N" refs clickable
& $py scripts\link_tutorials.py 2>&1 | Add-Log   # new transcriptions -> pages per tutorial
