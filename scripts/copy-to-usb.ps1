<#
.SYNOPSIS
  Kopiert den PsyAssist-Stack auf einen USB-Stick (ohne node_modules/.venv).

.DESCRIPTION
  Ziel: an einem anderen Windows-PC mit Docker Desktop + Ollama neu starten.
  Schreibt nach Destination\psyassist\ und legt install-from-stick.ps1 + STICK-README.md ab.

.PARAMETER Destination
  Zielordner auf dem Stick, z. B. E:\ oder E:\prom-backup

.PARAMETER IncludeSecrets
  Kopiert auch configs\compose.env (Tenant/Client-IDs). Ohne Schalter nur die Example-Datei.

.PARAMETER IncludeDockerImages
  Speichert zusätzlich ausgewählte Compose-Images als prom-images.tar (groß, optional).

.EXAMPLE
  .\scripts\copy-to-usb.ps1 -Destination E:\

.EXAMPLE
  .\scripts\copy-to-usb.ps1 -Destination E:\prom-backup -IncludeSecrets
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$Destination,

    [switch]$IncludeSecrets,

    [switch]$IncludeDockerImages
)

$ErrorActionPreference = "Stop"

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$DestRoot = Join-Path $Destination "psyassist"
$ExcludeDirs = @(
    "node_modules",
    ".venv",
    "__pycache__",
    "dist",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".vite",
    "coverage",
    ".turbo",
    "htmlcov"
)

Write-Host "Quelle:  $RepoRoot"
Write-Host "Ziel:    $DestRoot"

if (-not (Test-Path $Destination)) {
    throw "Ziel existiert nicht: $Destination (Stick eingelegt? Laufwerksbuchstabe korrekt?)"
}

New-Item -ItemType Directory -Force -Path $DestRoot | Out-Null

$xdArgs = @()
foreach ($dir in $ExcludeDirs) {
    $xdArgs += "/XD"
    $xdArgs += $dir
}

Write-Host "Kopiere Projektdateien (ohne node_modules/.venv) ..."
& robocopy $RepoRoot $DestRoot /E /NFL /NDL /NJH /NJS /nc /ns /np @xdArgs /XF "*.pyc" "*.log" /R:2 /W:2 | Out-Null
$rc = $LASTEXITCODE
# robocopy: 0-7 = Erfolg / teilweise kopiert, >=8 = Fehler
if ($rc -ge 8) {
    throw "robocopy fehlgeschlagen (ExitCode $rc)"
}

# Secrets: compose.env nur auf Wunsch
$secretSrc = Join-Path $RepoRoot "configs\compose.env"
$secretDst = Join-Path $DestRoot "configs\compose.env"
if ($IncludeSecrets) {
    if (Test-Path $secretSrc) {
        Copy-Item -Force $secretSrc $secretDst
        Write-Host "Secrets: configs\compose.env mitkopiert."
    }
    else {
        Write-Warning "configs\compose.env nicht gefunden — nur Example liegt auf dem Stick."
    }
}
else {
    if (Test-Path $secretDst) {
        Remove-Item -Force $secretDst
    }
    Write-Host "Secrets: compose.env NICHT kopiert (nur Example). Bei Bedarf -IncludeSecrets nutzen."
}

# Install-Skript und Kurzreadme auf den Stick
$installScript = Join-Path $PSScriptRoot "install-from-stick.ps1"
$readmeSrc = Join-Path $PSScriptRoot "STICK-README.md"
Copy-Item -Force $installScript (Join-Path $DestRoot "install-from-stick.ps1")
Copy-Item -Force $readmeSrc (Join-Path $DestRoot "STICK-README.md")
Copy-Item -Force $readmeSrc (Join-Path $Destination "STICK-README.md")

if ($IncludeDockerImages) {
    $tar = Join-Path $Destination "prom-images.tar"
    Write-Host "Speichere Docker-Images nach $tar (kann dauern und groß werden) ..."
    $images = @(
        "prom-api",
        "prom-chat-web",
        "prom-settings-web",
        "prom-patient-web",
        "prom-survey-web",
        "prom-ingest"
    )
    $existing = @()
    foreach ($name in $images) {
        docker image inspect $name 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) {
            $existing += $name
        }
    }
    if ($existing.Count -eq 0) {
        Write-Warning "Keine prom-*-Images lokal gefunden. Zuerst einmal compose build ausführen."
    }
    else {
        & docker save @existing -o $tar
        if ($LASTEXITCODE -ne 0) {
            throw "docker save fehlgeschlagen"
        }
        Write-Host "Images gespeichert: $($existing -join ', ')"
    }
}

$size = (Get-ChildItem $DestRoot -Recurse -Force -ErrorAction SilentlyContinue |
    Measure-Object -Property Length -Sum).Sum
$mb = [math]::Round(($size / 1MB), 1)

Write-Host ""
Write-Host "Fertig. Kopiert nach: $DestRoot ($mb MB)"
Write-Host "Am Zielrechner: STICK-README.md lesen oder .\install-from-stick.ps1 ausführen."
if (-not $IncludeSecrets) {
    Write-Host "Hinweis: compose.env fehlt — am Ziel aus compose.example.env anlegen."
}
