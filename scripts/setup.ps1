# One-command Windows setup for pipeline_academic (PowerShell 5.1 compatible).
# Installs uv if needed, creates a Python 3.12 .venv, installs core packages, and runs the setup wizard.

$ErrorActionPreference = "Continue"

function Fail-Setup {
    param([string]$Message)
    Write-Host ""
    Write-Host "FAIL $Message"
    Write-Host "See docs/SETUP.md ('Manual setup') to finish this step by hand."
    exit 1
}

function Find-Uv {
    $cmd = Get-Command uv -ErrorAction SilentlyContinue
    if ($cmd) {
        return $cmd.Source
    }
    $candidates = @(
        (Join-Path $env:USERPROFILE ".local\bin\uv.exe"),
        (Join-Path $env:USERPROFILE ".cargo\bin\uv.exe")
    )
    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath $candidate) {
            return $candidate
        }
    }
    return $null
}

$RepoRoot = Split-Path -Parent $PSScriptRoot
try {
    Set-Location -LiteralPath $RepoRoot -ErrorAction Stop
} catch {
    Fail-Setup "Could not open the repository folder ($RepoRoot): $($_.Exception.Message)"
}

Write-Host "pipeline_academic setup (Windows)"
Write-Host "Repository folder: $RepoRoot"
Write-Host ""

Write-Host "Step 1: Checking for uv..."
$UvExe = Find-Uv
if (-not $UvExe) {
    Write-Host "uv is a small installer that fetches Python 3.12 and this project's packages for you."
    $reply = Read-Host "Install uv now from astral.sh? [Y/n]"
    $trimmed = $reply.Trim().ToLower()
    if ($trimmed -ne "" -and $trimmed -ne "y" -and $trimmed -ne "yes") {
        Fail-Setup "Setup stopped because uv was not installed."
    }
    Write-Host "Installing uv..."
    & powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    if ($LASTEXITCODE -ne 0) {
        Fail-Setup "Could not install uv (exit code $LASTEXITCODE)."
    }
    $LocalBin = Join-Path $env:USERPROFILE ".local\bin"
    if (Test-Path -LiteralPath $LocalBin) {
        $env:PATH = "$LocalBin;$env:PATH"
    }
    $UvExe = Find-Uv
    if (-not $UvExe) {
        Fail-Setup "uv installed, but uv.exe was not found on PATH or in $LocalBin."
    }
}
Write-Host "  ok uv is ready ($UvExe)"

Write-Host ""
Write-Host "Step 2: Preparing Python 3.12 environment (.venv)..."
$VenvDir = Join-Path $RepoRoot ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
if (-not (Test-Path -LiteralPath $VenvPython)) {
    & $UvExe venv --python 3.12 $VenvDir
    if ($LASTEXITCODE -ne 0) {
        Fail-Setup "Could not create the Python 3.12 virtual environment."
    }
    Write-Host "  ok created .venv"
} else {
    Write-Host "  ok using existing .venv"
}

Write-Host ""
Write-Host "Step 3: Installing core pipeline_academic packages..."
& $UvExe pip install --python $VenvPython -e .
if ($LASTEXITCODE -ne 0) {
    Fail-Setup "Could not install pipeline_academic into .venv."
}
Write-Host "  ok core packages installed."
Write-Host "  Add optional extras later if you need them:"
Write-Host '    uv pip install --python .venv\Scripts\python.exe -e ".[ai]"      (Gemini API SDK)'
Write-Host '    uv pip install --python .venv\Scripts\python.exe -e ".[google]"  (Google Calendar sync)'
Write-Host '    uv pip install --python .venv\Scripts\python.exe -e ".[canvas]"  (Canvas sync and unit outlines)'
Write-Host '    uv pip install --python .venv\Scripts\python.exe -e ".[pdf]"     (printed handbook and notes sheet; PyMuPDF, AGPL-3.0)'

Write-Host ""
Write-Host "Step 4: Starting the guided setup wizard..."
$PipelineScript = Join-Path $RepoRoot "scripts\pipeline.py"
& $VenvPython $PipelineScript init
if ($LASTEXITCODE -ne 0) {
    Fail-Setup "The setup wizard did not finish (exit code $LASTEXITCODE)."
}

Write-Host ""
Write-Host "ok Setup complete."
exit 0
