# Baut alle App-Images für den lokalen Kubernetes-Cluster (Docker Desktop / kind).
# Aufruf aus dem Repo-Root:
#   .\deploy\kubernetes\build-images.ps1
#   .\deploy\kubernetes\build-images.ps1 -Tag dev

param(
  [string]$Tag = "dev",
  [string]$Prefix = "prom"
)

$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")

$apps = @(
  @{ Name = "apps-api"; Context = "apps-api" },
  @{ Name = "apps-chat-web"; Context = "apps-chat-web" },
  @{ Name = "apps-settings-web"; Context = "apps-settings-web" },
  @{ Name = "apps-patient-web"; Context = "apps-patient-web" },
  @{ Name = "apps-survey-web"; Context = "apps-survey-web" },
  @{ Name = "apps-ingest"; Context = "apps-ingest" }
)

foreach ($app in $apps) {
  $image = "${Prefix}/$($app.Name):${Tag}"
  $ctx = Join-Path $root $app.Context
  Write-Host "Building $image ..." -ForegroundColor Cyan
  docker build -t $image $ctx
  if ($LASTEXITCODE -ne 0) {
    throw "Build fehlgeschlagen: $image"
  }
}

Write-Host "Fertig. Deploy z. B. mit:" -ForegroundColor Green
Write-Host "  kubectl apply -k deploy/kubernetes/overlays/dev"
