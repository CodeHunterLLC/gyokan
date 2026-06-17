# Run the full automated test gate (Python + PWA + mock e2e).
# Usage: .\scripts\run_all_tests.ps1 [-SkipE2E] [-SkipHostLive]
param([switch]$SkipE2E, [switch]$SkipHostLive)

$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
Set-Location $Root

$env:PYTHONPATH = "src"
$env:PYTHONIOENCODING = "utf-8"
$env:HF_HOME = if ($env:HF_HOME) { $env:HF_HOME } else { "D:\hf-cache" }
$env:TORCH_HOME = if ($env:TORCH_HOME) { $env:TORCH_HOME } else { "G:\gyokan-models\torch" }
$env:SBV2_MODEL_DIR = if ($env:SBV2_MODEL_DIR) { $env:SBV2_MODEL_DIR } else { "D:\gyokan-models\sbv2" }
$env:PIP_CACHE_DIR = if ($env:PIP_CACHE_DIR) { $env:PIP_CACHE_DIR } else { "D:\pip-cache" }
$env:HF_HUB_DISABLE_SYMLINKS = "1"

$py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "Missing venv: $py" }

Write-Host "== Gyokan test gate ==" -ForegroundColor Cyan

Write-Host "`n[1/3] Python pytest" -ForegroundColor Yellow
& $py -m pytest -q
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`n[2/3] PWA vitest" -ForegroundColor Yellow
Push-Location (Join-Path $Root "pwa")
npm test
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
Pop-Location

if (-not $SkipE2E) {
    Write-Host "`n[3/3] Mock e2e + evals" -ForegroundColor Yellow
    & $py scripts/run_mock_e2e.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} else {
    Write-Host "`n[3/3] Mock e2e skipped (-SkipE2E)" -ForegroundColor DarkGray
}

if (-not $SkipHostLive) {
    Write-Host "`n[host] tests/host/ (activates fugashi, LaBSE, genanki, fsrs)" -ForegroundColor Yellow
    & $py -m pytest tests/host/ -q
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

Write-Host "`nALL TEST GATES GREEN" -ForegroundColor Green
