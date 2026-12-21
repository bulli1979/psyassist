<#
.SYNOPSIS
  Stoppt den PsyAssist Docker-Compose-Stack.
#>
[CmdletBinding()]
param(
    [ValidateSet("full", "apps")]
    [string]$Profile = "full",

    [switch]$Volumes
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$envFile = Join-Path $Root "configs\compose.env"
if (-not (Test-Path $envFile)) {
    $envFile = Join-Path $Root "configs\compose.example.env"
}

$compose = Join-Path $Root "deploy\docker-compose.yml"
$args = @(
    "compose", "-f", $compose,
    "--env-file", $envFile,
    "--profile", $Profile,
    "down"
)
if ($Volumes) { $args += "-v" }

Write-Host "PsyAssist stoppen ..." -ForegroundColor Cyan
& docker @args
if ($LASTEXITCODE -ne 0) {
    throw "docker compose down fehlgeschlagen (Exit $LASTEXITCODE)"
}
