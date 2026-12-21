<#
.SYNOPSIS
  Legt lokale Config-Dateien aus den Example-Vorlagen an (nur wenn sie noch fehlen).
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $false)]
    [string]$Root = (Split-Path -Parent $PSScriptRoot)
)

$ErrorActionPreference = "Stop"
$configDir = Join-Path $Root "configs"

$pairs = @(
    @{ Example = "compose.example.env"; Target = "compose.env" },
    @{ Example = "api.docker.example.yaml"; Target = "api.docker.yaml" },
    @{ Example = "ingest.docker.example.yaml"; Target = "ingest.docker.yaml" },
    @{ Example = "api.local.example.yaml"; Target = "api.local.yaml" }
)

foreach ($pair in $pairs) {
    $examplePath = Join-Path $configDir $pair.Example
    $targetPath = Join-Path $configDir $pair.Target
    if (Test-Path $targetPath) {
        continue
    }
    if (-not (Test-Path $examplePath)) {
        throw "Example fehlt: $examplePath"
    }
    Copy-Item $examplePath $targetPath
    Write-Host "configs\$($pair.Target) aus $($pair.Example) angelegt." -ForegroundColor Yellow
}