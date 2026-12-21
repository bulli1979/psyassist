$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "== API: install dev deps + pytest + ruff ==" -ForegroundColor Cyan
Push-Location apps-api
if (-not (Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python -m pip install -q -r requirements-dev.txt
$env:PYTHONPATH = "src"
.\.venv\Scripts\python -m pytest --cov=prom_api --cov-report=term-missing
.\.venv\Scripts\python -m ruff check src tests
Pop-Location

Write-Host "== Ingest: pytest ==" -ForegroundColor Cyan
Push-Location apps-ingest
if (-not (Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python -m pip install -q -r requirements.txt pytest
.\.venv\Scripts\python -m pytest
Pop-Location

Write-Host "== Frontend tests ==" -ForegroundColor Cyan
& "$PSScriptRoot\run-frontend-tests.ps1"

Write-Host "All checks finished." -ForegroundColor Green
