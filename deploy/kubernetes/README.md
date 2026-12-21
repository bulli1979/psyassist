# Kubernetes

Der gesamte PROM-Stack (API, vier Web-Apps, Ingest) ist hier als Kustomize-Baum hinterlegt. Die Manifeste entsprechen dem Docker-Compose-Profil `apps` und optional dem Profil `full` (Postgres, Qdrant, Neo4j).

## Überblicke

| Overlay | Zweck |
|---|---|
| `overlays/dev` | Apps + lokaler Storage (PVC) + NodePorts |
| `overlays/full` | wie `dev`, plus Postgres, Qdrant, Neo4j und Remote-Storage-Config |
| `overlays/prod` | ClusterIP + Ingress (`*.prom.local`) |

NodePorts im Dev-Overlay:

| Dienst | URL |
|---|---|
| API | http://localhost:30808 |
| Chat | http://localhost:30000 |
| Settings | http://localhost:30001 |
| Patienten | http://localhost:30002 |
| Umfrage | http://localhost:30003 |

## Voraussetzungen

1. Ein lokaler Cluster (Docker Desktop Kubernetes, kind oder minikube).
2. Gebaute Images mit Tag `dev` bzw. `latest`.
3. Angepasstes Secret `prom-auth` (Entra-Tenant und SPA-Client-IDs).
4. Für Chat/Embeddings: Ollama auf dem Host. Unter Docker Desktop erreicht der Pod oft `http://host.docker.internal:11434`. Unter kind setzen Sie `OLLAMA_BASE_URL` in der ConfigMap `prom-runtime` auf die Host-IP.

## Images bauen

Aus dem Repo-Root:

```powershell
.\deploy\kubernetes\build-images.ps1 -Tag dev
```

Das Skript baut `prom/apps-api:dev`, die vier Web-Images und `prom/apps-ingest:dev`. Das API-Image enthält `vendor/gi_ps` und Liberation-Fonts für PDFs.

## Secret setzen

Bearbeiten Sie vor dem Apply `base/secret.yaml` (oder patchen Sie das Secret nach dem Apply) und ersetzen Sie die `REPLACE_*`-Platzhalter durch die Werte aus `configs/compose.env`.

```powershell
kubectl -n prom create secret generic prom-auth `
  --from-literal=ENTRA_TENANT_ID=... `
  --from-literal=AUTH_AUDIENCE=api://prom-api `
  --from-literal=CHAT_CLIENT_ID=... `
  --from-literal=SETTINGS_CLIENT_ID=... `
  --from-literal=PATIENT_CLIENT_ID=... `
  --from-literal=API_SCOPE=api://prom-api/.default `
  --from-literal=DATABASE_URL=postgresql://prom:prom@postgres:5432/prom `
  --from-literal=NEO4J_PASSWORD=changeme `
  --dry-run=client -o yaml | kubectl apply -f -
```

## Deploy

```powershell
# Apps mit lokalem Storage (entspricht Compose --profile apps)
kubectl apply -k deploy/kubernetes/overlays/dev

# Zusätzlich Postgres / Qdrant / Neo4j (entspricht --profile full)
kubectl apply -k deploy/kubernetes/overlays/full

# Ingress-Variante (nginx Ingress Controller nötig)
kubectl apply -k deploy/kubernetes/overlays/prod
```

Status prüfen:

```powershell
kubectl -n prom get pods,svc,ingress,pvc
kubectl -n prom rollout status deploy/api
```

## Persistenz

API und Ingest teilen das PVC `prom-data` (Patienten, Surveys, PDFs, Vektoren, Graph). Der Ingest-Pod wird per Pod-Affinity auf denselben Node wie die API gelegt, damit das `ReadWriteOnce`-Volume funktioniert. Der Watch-Ordner liegt auf `prom-ingest-in`.

## PDF und gi_ps

Im Cluster ist kein Windows-Font-Mount nötig. Das API-Image bringt `vendor/gi_ps` und verlinkte Liberation-Fonts unter `/fonts/` mit.

## Struktur

```text
kubernetes/
  base/           # Namespace, PVC, Secret, API, Webs, Ingest, ConfigMaps
  overlays/dev/   # NodePorts + Image-Tag dev
  overlays/full/  # + Postgres/Qdrant/Neo4j + api.full.yaml
  overlays/prod/  # Ingress + öffentliche *.prom.local-URLs
  build-images.ps1
```
