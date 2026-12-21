<#
.SYNOPSIS
  Startet den PsyAssist-Stack mit Docker Compose.

.PARAMETER Profile
  Compose-Profil: full (Default), apps oder s3 (zusätzlich zu full/apps).

.PARAMETER Detached
  Im Hintergrund starten (-d).

.PARAMETER Build
  Images neu bauen (Default: an). Mit -Build:$false überspringen.

.EXAMPLE
  .\scripts\start.ps1
  .\scripts\start.ps1 -Profile apps
  .\scripts\start.ps1 -Detached
#>
[CmdletBinding()]
param(
    [ValidateSet("full", "apps")]
    [string]$Profile = "full",

    [switch]$Detached,

    [bool]$Build = $true,

    [switch]$WithS3
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

& (Join-Path $PSScriptRoot "ensure-configs.ps1") -Root $Root

$envFile = Join-Path $Root "configs\compose.env"
if (-not (Test-Path $envFile)) {
    throw "configs\compose.env fehlt — ensure-configs.ps1 sollte sie aus compose.example.env angelegt haben."
}

$compose = Join-Path $Root "deploy\docker-compose.yml"
$args = @(
    "compose", "-f", $compose,
    "--env-file", $envFile,
    "--profile", $Profile
)
if ($WithS3) { $args += @("--profile", "s3") }
$args += "up"
if ($Build) { $args += "--build" }
if ($Detached) { $args += "-d" }

Write-Host "PsyAssist starten (Profil=$Profile) ..." -ForegroundColor Cyan
Write-Host ("docker " + ($args -join " ")) -ForegroundColor DarkGray
& docker @args
if ($LASTEXITCODE -ne 0) {
    throw "docker compose up fehlgeschlagen (Exit $LASTEXITCODE)"
}

Write-Host ""
Write-Host "URLs:" -ForegroundColor Green
Write-Host "  API        http://localhost:8080"
Write-Host "  Chat       http://localhost:3000"
Write-Host "  Settings   http://localhost:3001"
Write-Host "  Patienten  http://localhost:3002"
Write-Host "  Survey     http://localhost:3003"
