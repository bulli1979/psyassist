# apps-api

Open-Source-Backend-API (FastAPI) für Graph, Survey, Chat, Settings und Ingest im PROM-Klinikkontext.

Die API lauscht auf Port **8080**. Geschützte Routen erwarten ein gültiges Entra-Bearer-Token. Tenant und Audience kommen aus der Umgebung.

## Lizenz

Dieses Projekt steht unter der [Apache License 2.0](LICENSE): freie Nutzung, Änderung und Weitergabe (auch kommerziell), unter den Bedingungen der Lizenz („AS IS“, ohne Gewähr).

## Was die API abdeckt

Über `/graph` verwalten Sie Patienten, Wellen, Dokumente und Ähnlichkeitssuche. `/survey` ist öffentlich über Code und Session-UUID: Access, Antworten speichern und Abschließen. Nach dem Abschluss starten Hintergrundaufgaben die PDF-Erzeugung. `/admin` hält Wellenplan und Fragebogen-Registry. `/chat` liefert den RAG-Chat. `/settings` steuert Runtime-Config und Storage-Strategien. `/ingest` nimmt CSV-/JSON-Uploads entgegen und startet Läufe aus `local_db` oder optional `local_files`.

Fragebogen-Seeds liegen unter `questionnaires/`. Die Soft-Validierung der Diagnosen nutzt `questionnaires/diagnosis_catalog.json` (ICD-10-GM). Die PDF-Pipeline nutzt `vendor/gi_ps` und die Module unter `prom_api/reports/`.

## Lokal starten

```powershell
cd apps-api
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
$env:PYTHONPATH='src'
$env:AUTH_MODE='msal'
$env:ENTRA_TENANT_ID='<dev-tenant-guid>'
$env:AUTH_AUDIENCE='api://prom-api'
$env:CONFIG_PATH='api.local.yaml'
uvicorn prom_api.main:app --reload --port 8080
```

Der Health-Check unter `GET http://localhost:8080/health` braucht keine Authentifizierung.

## Storage

Über `storage.*.strategy` in der Config wählen Sie pro Concern die Strategie. Standard ist `local` (Ordner unter dem Data-Root). Alternativen sind `postgres`, `qdrant`, `neo4j` und `s3`.

## Tests

```powershell
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m ruff check src tests
```

## Docker

```powershell
docker build -t apps-api .
docker run -p 8080:8080 `
  -e AUTH_MODE=dev `
  -e CONFIG_PATH=/config/api.yaml `
  -v ${PWD}/api.example.yaml:/config/api.yaml:ro `
  apps-api
```

Das Image enthält `vendor/gi_ps` und Liberation-Fonts unter `/fonts/` für PDF-Berichte. Config und Secrets kommen aus Environment und gemounteter YAML.

## Verwandte Repositories

- `apps-patient-web`, `apps-survey-web`, `apps-chat-web`, `apps-settings-web` (Frontends)
- `apps-ingest` (optionaler Embedding-/Datei-Worker)
