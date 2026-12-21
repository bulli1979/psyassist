<p align="center">
  <img src="assets/logo-wordmark.svg" alt="PsyAssist" width="320" />
</p>

<p align="center">
  <strong>Open-Source-Plattform zur Unterstützung psychosomatischer Versorgung</strong>
</p>

<br />

PsyAssist bündelt Erhebung, Verlauf, Auswertung und fachliche Abfragen – zunächst mit PROM-/Basisdokumentation (u. a. GIPSY/gi-ps), bewusst erweiterbar um weitere klinische Faktoren, Instrumente und Module.

Marken-Assets (SVG): [Wortmarke](assets/logo-wordmark.svg) · [Icon](assets/logo-icon.svg)

## Lizenz

[Apache License 2.0](LICENSE) – freie Nutzung, Änderung und Weitergabe (auch kommerziell), unter den Bedingungen der Lizenz („AS IS“, ohne Gewähr).

## Was enthalten ist

| Ordner | Rolle | Port |
|--------|--------|------|
| [`apps-api`](apps-api/README.md) | Backend (Patienten, Wellen, Survey, Chat, Admin, Ingest) | 8080 |
| [`apps-patient-web`](apps-patient-web/README.md) | Klinik-UI | 3002 |
| [`apps-survey-web`](apps-survey-web/README.md) | Patienten-Umfrage (Code/Deeplink) | 3003 |
| [`apps-chat-web`](apps-chat-web/README.md) | RAG-Chat | 3000 |
| [`apps-settings-web`](apps-settings-web/README.md) | Einstellungen & Ingest-UI | 3001 |
| [`apps-ingest`](apps-ingest/README.md) | optionaler Embedding-/Datei-Worker | — |
| [`deploy`](deploy/README.md) | Docker Compose / Kubernetes | — |
| [`configs`](configs/README.md) | Beispiel-Configs (ohne Secrets) | — |
| [`docs`](docs/) | Architektur- und RAG-Notizen | — |
| [`vendor/gi_ps`](vendor/gi_ps/) | PDF-Auswertungshilfe (gi-ps) | — |

## Leitidee

- **Psychosomatik zuerst:** nicht nur einzelne PROM-Scores, sondern Unterstützung im Versorgungsalltag (Aufnahme, Verlauf, Entlassung, Gruppen, Fachfragen).
- **Erweiterbar:** weitere Fragebögen, Kennzahlen, Module und Datenquellen sollen sich anbinden lassen, ohne die Plattform neu zu schneiden.
- **Open Source:** ein Monorepo – ein Clone, ein Compose-Stack.

## Schnellstart (Docker)

```powershell
cd psyassist
.\scripts\start.ps1
```

Alternativ manuell:

```powershell
copy configs\compose.example.env configs\compose.env
# Tenant/Client-IDs in compose.env eintragen (oder AUTH_MODE=dev)

docker compose -f deploy/docker-compose.yml --env-file configs/compose.env --profile full up --build
```

Profile:

- `apps` – Apps mit lokalem Storage
- `full` – inkl. Postgres, Qdrant, Neo4j

Stoppen: `.\scripts\stop.ps1`

## Lokal ohne Docker

Siehe die READMEs der einzelnen Apps. Typischer Einstieg: [`apps-api/README.md`](apps-api/README.md).

## Hinweis zur Herkunft

Dieses Monorepo ist die produktnahe Laufzeit-Plattform. Thesis-/Literatur-Material und klinikspezifische Rohquellen gehören nicht hierher.
