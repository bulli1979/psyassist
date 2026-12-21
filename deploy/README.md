# PsyAssist – Projektübersicht und Deploy

Dieses Verzeichnis startet und orchestriert den PsyAssist-Stack. Die Gesamtarchitektur ist hier beschrieben. Die einzelnen Anwendungen haben eigene READMEs unter `apps-*/`.

Der PDF-Renderer `gi_ps` liegt unter `vendor/gi_ps` (Compose-Mount) sowie als Kopie unter `apps-api/vendor/gi_ps`.

---

## 1. Zielbild

Klinikpersonal legt Patienten an, steuert Messzeitpunkte und sieht Auswertungen sowie PDFs. Patienten füllen Fragebögen mobil per Zugangscode oder Deeplink aus – ohne eigenes Login. Das Backend speichert Sessions, berechnet Kennzahlen, erzeugt Berichte und hält Graph sowie Vektorindex aktuell. Im Chat stellt Fachpersonal Fragen und erhält kurze, aus den Daten begründete Antworten mit Quellenangaben.

Früher liefen die Daten über LimeSurvey und E-Mail an ein Gruppenpostfach, die Auswertung war manuell. Der Soll-Zustand ist die eigene Survey-App mit Wellen und Sessions, anschließendem Ingest sowie Chat und PDF-Berichten.

---

## 2. Architektur-Skizze

### 2.1 Systemübersicht

Klinik-Apps (Patienten, Chat, Settings) sprechen die API mit Entra/MSAL an. Die Umfrage-App ist öffentlich und erreicht nur die Survey-Routen. Die API schreibt über austauschbare Storage-Strategien in App-Daten, Dokumente, Vektoren und Graph. Ollama auf dem Host liefert Embedding und LLM; optional kommen Postgres, Qdrant, Neo4j und der Ingest-Watcher hinzu.

```mermaid
flowchart TB
  subgraph Klinik["Klinikpersonal (Entra / MSAL)"]
    PAT[apps-patient-web<br/>:3002]
    CHAT[apps-chat-web<br/>:3000]
    SET[apps-settings-web<br/>:3001]
  end

  subgraph Patient["Patient mobil – kein Login"]
    SUR[apps-survey-web<br/>:3003]
  end

  subgraph Backend["apps-api :8080"]
    API[FastAPI]
    GRAPH["/graph"]
    SURV["/survey"]
    ADM["/admin"]
    CAPI["/chat"]
    SETT["/settings"]
    ING["/ingest"]
    PDF[PDF-Reports<br/>gi_ps]
  end

  subgraph Persistenz["Storage – Strategy Pattern"]
    DB[(App-Daten<br/>local / Postgres)]
    DOC[(Dokumente PDF<br/>local / S3)]
    VEC[(Vektoren<br/>local / Qdrant)]
    GDB[(Graph<br/>local / Neo4j)]
  end

  subgraph Optional["Host / Compose-Profile"]
    OLL[Ollama<br/>LLM + Embedding]
    INGW[apps-ingest<br/>Datei-Watcher]
    PG[(Postgres)]
    QD[(Qdrant)]
    NJ[(Neo4j)]
  end

  PAT --> GRAPH
  PAT --> ADM
  CHAT --> CAPI
  SET --> SETT
  SET --> ING
  SUR --> SURV

  API --> DB
  API --> DOC
  API --> VEC
  API --> GDB
  PDF --> DOC
  SURV --> PDF
  CAPI --> VEC
  CAPI --> OLL
  ING --> VEC
  INGW --> VEC
```

### 2.2 Ablauf von der Aufnahme bis zum Chat

Zuerst legt die Klinik einen Patienten an und richtet die Wellen ein. Der Patient erhält einen Zugangscode oder Deeplink, beantwortet die Fragebögen und schließt die Session ab. Daraufhin erzeugt die API die PDFs. Über Settings wird der Ingest angestoßen (`local_db` oder optional ein CSV-Upload). Anschließend stehen Vektoren und Graph für den Chat bereit.

```mermaid
sequenceDiagram
  participant K as Klinik (patient-web)
  participant A as API
  participant P as Patient (survey-web)
  participant S as Settings / Ingest
  participant C as Chat-UI

  K->>A: Patient anlegen + Wellen
  K->>K: Zugangscode / Deeplink
  P->>A: /survey/access + Antworten
  P->>A: Session complete
  A->>A: PDFs (Befragung, Screening, Zusammenfassung)
  S->>A: Ingest local_db (oder CSV-Upload)
  A->>A: Vektoren + Graph upsert
  C->>A: Chat-Frage
  A->>C: RAG-Kontext + LLM-Antwort + Quellen
```

### 2.3 Fragebogen- und Berichtspfad

Die Fragetexte liegen als JSON unter `apps-survey-web/public/questionnaires/`. Die API-Registry merkt sich nur die Zuordnung von Fragebogen-ID zum Dateinamen. Nach dem Abschluss einer Session startet ein Hintergrundauftrag: Für jeden ausgefüllten PROM-/JIPSI-Bogen entsteht `befragung-mz-N.pdf`, bei Screening zusätzlich `screening-mz-N.pdf`, und die `zusammenfassung.pdf` wird nach jeder Runde neu geschrieben. Die Pfade landen im Patientenprofil. Der Ingest übernimmt die Texte in den Vektorindex und aktualisiert den Graphen für den RAG-Chat.

```text
Fragebogen-JSON → Session (draft → completed) → PDFs → Profil → Ingest → Vektoren/Graph → Chat
```

---

## 3. Komponenten (geplante Repos)

Jeder Ordner unter `apps-*` kann später ein eigenes Git-Repository werden. Der Plan dazu steht in [`APP_PLAN.md`](../APP_PLAN.md).

- [`apps-api`](../apps-api/README.md) auf Port 8080 ist das Backend mit Graph, Survey, Chat, Settings, Ingest und PDF-Erzeugung. Geschützte Routen verlangen ein Entra-JWT.
- [`apps-chat-web`](../apps-chat-web/README.md) auf Port 3000 ist die Chat-Oberfläche für Fachpersonal (MSAL).
- [`apps-settings-web`](../apps-settings-web/README.md) auf Port 3001 verwaltet Einstellungen, CSV-Uploads und Ingest-Läufe (Admin).
- [`apps-patient-web`](../apps-patient-web/README.md) auf Port 3002 ist die Patientenakte inklusive Wellen und Admin-Plan.
- [`apps-survey-web`](../apps-survey-web/README.md) auf Port 3003 ist die öffentliche mobile Umfrage.
- [`apps-ingest`](../apps-ingest/README.md) ist ein optionaler Datei-Watcher Richtung Vektorstore.
- [`configs`](../configs/README.md) enthält Beispiel-Configs ohne Secrets.

Für Entra gilt: Die Rolle `PromChat.User` öffnet Chat und Patienten-App. `PromChat.Admin` darf Settings schreiben und Ingest anstoßen. Die Survey-App braucht kein MSAL; der Zugang reicht über Code oder Session-UUID.

---

## 4. Persistenz

Die Speicherorte sind nicht fest verdrahtet. Eine Factory liest `storage.*.strategy` aus der API-Config. Lokal liegen App-Daten unter `/data/db`, Dokumente unter `/data/documents`, Vektoren unter `/data/vectors` und der Graph unter `/data/graph`. In Produktion können dieselben Concerns auf PostgreSQL, S3, Qdrant und Neo4j umgestellt werden.

Unter Docker hängt das Volume `prom_data` als `/data` im API-Container. Vorlagen: `configs/api.docker.example.yaml` → lokale `api.docker.yaml` (gitignored); Schema siehe `configs/api.example.yaml`.

---

## 5. Datenquellen und Ingest

Im Normalbetrieb importiert die Settings-App abgeschlossene Survey-Sessions mit `POST /ingest/run` und der Quelle `local_db`. CSV- oder JSON-Upload dient der Migration und Demo. Optional kann ein Watch-Ordner unter `deploy/ingest-in` genutzt werden (`local_files`).

Die frühere LimeSurvey-Anbindung per RemoteControl ist entfernt. Damit gi-ps-PDFs aus CSV entstehen, braucht der Import das zusammengeführte Excel-Layout mit Spalten wie `Sortierung`, `ID` und `Messzeitpunkt` an den erwarteten Positionen.

Wie Chat und RAG im Detail zusammenspielen, steht in [`../docs/chat-rag.md`](../docs/chat-rag.md).

---

## 6. Schnellstart mit Docker

Sie brauchen Docker und eine lokale Env-Datei aus der Vorlage. Für Chat und Embeddings sollte Ollama auf dem Host laufen.

Empfohlen:

```powershell
.\scripts\start.ps1                 # Profil full
.\scripts\start.ps1 -Profile apps
.\scripts\stop.ps1
```

Manuell:

```powershell
copy configs\compose.example.env configs\compose.env
# ENTRA_TENANT_ID, Client-IDs und AUTH_AUDIENCE setzen

# Apps mit lokalem Dateisystem-Storage
docker compose -f deploy/docker-compose.yml --env-file configs/compose.env --profile apps up --build

# Zusätzlich Postgres, Qdrant und Neo4j
docker compose -f deploy/docker-compose.yml --env-file configs/compose.env --profile full up --build

# Optional S3-kompatibler Object-Store
docker compose -f deploy/docker-compose.yml --env-file configs/compose.env --profile apps --profile s3 up --build
```

Danach erreichen Sie die API unter http://localhost:8080/health, Chat unter http://localhost:3000, Settings unter http://localhost:3001, die Patienten-App unter http://localhost:3002 und die Umfrage unter http://localhost:3003.

Hinweise zur USB-Neuinstallation stehen in [`../scripts/STICK-README.md`](../scripts/STICK-README.md). Der optionale Watch-Ordner ist in [`ingest-in/README.md`](ingest-in/README.md) beschrieben. Ohne Docker starten Sie die API wie in [`../apps-api/README.md`](../apps-api/README.md) und der Root-[`../README.md`](../README.md).

---

## 7. Importlauf löschen

Die folgenden Befehle entfernen Patienten, Befragungen, PDFs, Vektorindex und Graph im API-Volume und legen die Postgres-Datenbank `prom` leer neu an. Die Datei-Einstellungen und Datei-Chats bleiben erhalten.

```powershell
docker exec prom-api-1 sh -c "rm -rf /data/db/patients /data/db/surveys /data/documents; rm -f /data/vectors/index.json /data/graph/patients.json; mkdir -p /data/db/patients /data/db/surveys /data/documents"
docker exec prom-postgres-1 psql -U prom -d postgres -c "DROP DATABASE IF EXISTS prom WITH (FORCE);"
docker exec prom-postgres-1 psql -U prom -d postgres -c "CREATE DATABASE prom OWNER prom;"
```

---

## 8. Kubernetes

Der Stack ist vollständig über Kustomize deploybar. Details, NodePorts, Secrets und Overlay-Unterschiede stehen in [`kubernetes/README.md`](kubernetes/README.md).

Kurzablauf:

```powershell
.\deploy\kubernetes\build-images.ps1 -Tag dev
# Secret prom-auth mit echten Entra-Werten setzen (siehe kubernetes/README.md)
kubectl apply -k deploy/kubernetes/overlays/dev
```

`overlays/dev` entspricht Compose `--profile apps` (lokaler Storage, NodePorts 30808/30000–30003). `overlays/full` ergänzt Postgres, Qdrant und Neo4j. `overlays/prod` nutzt Ingress unter `*.prom.local`. API und Ingest teilen ein PVC; das API-Image enthält `gi_ps` und Fonts für PDFs.

---

## 9. Tests

Übergeordnet prüfen Sie den Stack mit `.\scripts\run-all-checks.ps1`. Die Frontend-Unit-Tests laufen über `.\scripts\run-frontend-tests.ps1`. Browser-Tests inklusive Screenshots starten Sie in der Survey-App mit `npm run test:e2e`.

---

## 10. Was bewusst außerhalb liegt

Thesis-Material (`literatur/`, `frageboegen/`, LaTeX/`vs/`, Legacy-`document-cration/`) gehört nicht in dieses Repo. Die Runtime nutzt `vendor/gi_ps` bzw. `apps-api/vendor/gi_ps`.

---

## 11. Weiterlesen

Import, PDF und Chat sind in [`../docs/chat-rag.md`](../docs/chat-rag.md) vertieft. Der Knowledge-Graph ist in [`../docs/knowledge-graph-plan.md`](../docs/knowledge-graph-plan.md) beschrieben. Die Config-Dateien stehen in [`../configs/README.md`](../configs/README.md).
