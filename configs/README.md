# configs

Geteilte **Example-**Konfigurationen für PsyAssist. Secrets und lokale Anpassungen gehören nicht ins Repository.

## Example → lokal (gitignored)

| Example (im Repo) | Lokale Datei (nicht committen) | Zweck |
|-------------------|-------------------------------|--------|
| `compose.example.env` | `compose.env` | Docker Compose: Auth, URLs, Ollama, DB |
| `auth.example.env` | (Inhalt in `compose.env`) | Auth-Keys als Referenz |
| `api.docker.example.yaml` | `api.docker.yaml` | API-Storage/CORS im Compose-Stack |
| `ingest.docker.example.yaml` | `ingest.docker.yaml` | Ingest-Worker im Compose-Stack |
| `api.local.example.yaml` | `api.local.yaml` | API ohne Docker (`uvicorn`) |
| `api.example.yaml` | — | Referenz-Schema Storage/Auth |
| `patient.example.yaml` | — | Patienten-Web (Build-Zeit) |
| `survey.example.yaml` | — | Umfrage-Web |
| `ingest.example.yaml` | — | Ingest-Worker (lokal) |

Anlegen (PowerShell im Repo-Root):

```powershell
.\scripts\ensure-configs.ps1
```

`.\scripts\start.ps1` ruft dasselbe automatisch auf, bevor Compose startet.

## Docker starten

```powershell
.\scripts\start.ps1
```

Manuell: `compose.env` aus `compose.example.env` kopieren, Tenant/Client-IDs eintragen (oder `AUTH_MODE=dev`). `api.docker.yaml` und `ingest.docker.yaml` aus den jeweiligen `*.example.*`-Dateien ableiten.

Kubernetes-Configs: `../deploy/kubernetes/` (siehe README dort).