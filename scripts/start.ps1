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

$envFile = Join-Path $Root "configs\compose.env"
$envExample = Join-Path $Root "configs\compose.example.env"
if (-not (Test-Path $envFile)) {
    if (-not (Test-Path $envExample)) {
        throw "Weder configs\compose.env noch configs\compose.example.env gefunden."
    }
    Copy-Item $envExample $envFile
    Write-Host "configs\compose.env aus Beispiel angelegt – Tenant/Client-IDs prüfen (oder AUTH_MODE=dev)." -ForegroundColor Yellow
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
