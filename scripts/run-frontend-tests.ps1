$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$apps = @(
  'apps-chat-web',
  'apps-settings-web',
  'apps-patient-web',
  'apps-survey-web'
)

$failed = @()
foreach ($app in $apps) {
  Write-Host "`n========== $app ==========" -ForegroundColor Cyan
  Push-Location (Join-Path $root $app)
  try {
    npm test
    if ($LASTEXITCODE -ne 0) {
      $failed += $app
    }
  } finally {
    Pop-Location
  }
}

if ($failed.Count -gt 0) {
  Write-Host "`nFailed apps: $($failed -join ', ')" -ForegroundColor Red
  exit 1
}

Write-Host "`nAll frontend tests passed." -ForegroundColor Green
exit 0
