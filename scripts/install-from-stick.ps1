<#
.SYNOPSIS
  Installiert den vom Stick kopierten PsyAssist-Stack und startet Docker Compose (Profil full).

.DESCRIPTION
  Erwartet, in dem Ordner zu liegen, der auf dem Stick als psyassist\ abgelegt wurde
  (mit deploy\, configs\, apps-*\). Oder du übergibst -Source.

.PARAMETER Source
  Pfad zum kopierten psyassist-Ordner (Default: Ordner dieses Skripts).

.PARAMETER Target
  Installationsziel auf der Festplatte, z. B. D:\dev\git\privat\Studium\psyassist

.PARAMETER LoadDockerImages
  Lädt prom-images.tar vom Stick-Elternordner oder aus Source\, falls vorhanden.

.PARAMETER SkipStart
  Nur kopieren / Env prüfen, Compose nicht starten.

.EXAMPLE
  # Stick unter E:\psyassist — auf Festplatte installieren und starten
  E:\psyassist\install-from-stick.ps1 -Target D:\dev\git\privat\Studium\psyassist

.EXAMPLE
  .\install-from-stick.ps1 -Target D:\prom -LoadDockerImages
#>
[CmdletBinding()]
param(
    [string]$Source = $PSScriptRoot,

    [Parameter(Mandatory = $true)]
    [string]$Target,

    [switch]$LoadDockerImages,

    [switch]$SkipStart
)

$ErrorActionPreference = "Stop"

$Source = Resolve-Path $Source
if (-not (Test-Path (Join-Path $Source "deploy\docker-compose.yml"))) {
    throw "Kein Compose-File unter $Source\deploy — falscher Ordner?"
}

Write-Host "Quelle: $Source"
Write-Host "Ziel:   $Target"

New-Item -ItemType Directory -Force -Path $Target | Out-Null
Write-Host "Kopiere nach Festplatte ..."
& robocopy $Source $Target /E /NFL /NDL /NJH /NJS /nc /ns /np /R:2 /W:2 | Out-Null
if ($LASTEXITCODE -ge 8) {
    throw "robocopy fehlgeschlagen (ExitCode $LASTEXITCODE)"
}

& (Join-Path $Target "scripts\ensure-configs.ps1") -Root $Target

$envFile = Join-Path $Target "configs\compose.env"
if (-not (Test-Path $envFile)) {
    throw "configs\compose.env fehlt nach ensure-configs."
}
if (-not $SkipStart -and (Select-String -Path $envFile -Pattern "REPLACE_TENANT_ID" -Quiet)) {
    Write-Host "configs\compose.env enthält noch Platzhalter — bitte ENTRA_TENANT_ID / Client-IDs eintragen (oder AUTH_MODE=dev)."
    Write-Host "Datei: $envFile"
    notepad $envFile
    Write-Host "Weiter mit Enter, wenn die Env gespeichert ist ..."
    [void][System.Console]::ReadLine()
}
else {
    Write-Host "configs\compose.env ist vorhanden."
}

if ($LoadDockerImages) {
    $candidates = @(
        (Join-Path $Source "prom-images.tar"),
        (Join-Path (Split-Path $Source -Parent) "prom-images.tar")
    )
    $tar = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
    if ($tar) {
        Write-Host "Lade Docker-Images aus $tar ..."
        docker load -i $tar
        if ($LASTEXITCODE -ne 0) {
            throw "docker load fehlgeschlagen"
        }
    }
    else {
        Write-Warning "prom-images.tar nicht gefunden — Images werden per compose build gebaut."
    }
}

Write-Host ""
Write-Host "Voraussetzungen am Ziel-PC:"
Write-Host "  - Docker Desktop läuft"
Write-Host "  - Ollama läuft, Modelle: qwen3-embedding:4b und qwen2.5:latest"
Write-Host "    ollama pull qwen3-embedding:4b"
Write-Host "    ollama pull qwen2.5:latest"
Write-Host ""

if ($SkipStart) {
    Write-Host "SkipStart gesetzt. Start manuell:"
    Write-Host "  cd `"$Target`""
    Write-Host "  docker compose -f deploy/docker-compose.yml --env-file configs/compose.env --profile full up --build"
    exit 0
}

docker version | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw "Docker ist nicht erreichbar. Docker Desktop starten und Skript erneut ausführen."
}

Set-Location $Target
Write-Host "Starte Stack (Profil full, --build) ..."
docker compose -f deploy/docker-compose.yml --env-file configs/compose.env --profile full up --build -d
if ($LASTEXITCODE -ne 0) {
    throw "docker compose up fehlgeschlagen"
}

Write-Host ""
Write-Host "Stack gestartet."
Write-Host "  API:       http://localhost:8080/health"
Write-Host "  Chat:      http://localhost:3000"
Write-Host "  Settings:  http://localhost:3001"
Write-Host "  Patienten: http://localhost:3002"
Write-Host "CSV ggf. erneut in Settings hochladen (Volume kommt nicht vom Stick)."
