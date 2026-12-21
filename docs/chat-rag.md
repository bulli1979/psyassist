# Chat, Import, RAG und Graph

Stand der lokalen Implementierung. Die Antwort im Chat entsteht **nicht** aus einem fertigen JSON-Template. JSON und PDFs sind die gespeicherten Datenquellen; die Antwort wird zur Laufzeit aus Suche und LLM zusammengesetzt.

## Überblick

```text
Survey-App (Sessions) | optional CSV-Migration
    → Patienten + Befragungen + Kennzahlen
    → gestylte PDFs (gi-ps aus document-cration)
    → Vektorindex (RAG)
    → lokaler Patientengraph

Frage im Chat
    → Embedding der Frage
    → Vektorsuche (bei „Patient N“ nur diese Person)
    → Kontext: zuerst Zusammenfassung, dann Treffer
    → LLM (Ollama) schreibt Markdown-Antwort
    → Frontend zeigt Markdown + klickbare Quellen
```

| Schicht | Was liegt dort | Rolle im Chat |
|---|---|---|
| Patienten / Surveys | `/data/db/patients`, `/data/db/surveys` | Stammdaten, Antworten, Kennzahlen |
| Dokumente | `/data/documents/{patient}/…pdf` | Quellen-Links, Klinik-PDFs |
| Vektorindex | `/data/vectors/index.json` | Ähnlichkeitssuche für RAG |
| Graph (lokal) | `/data/graph/patients.json` | Ähnliche Patienten, nicht der Chat-Text |
| Chat-UI | `apps-chat-web` | Anzeige, Markdown, Quellen öffnen |

`document-cration/` liefert den PDF-Renderer (`gi_ps`), läuft aber nicht als Service im Compose-Stack.

## Was der CSV-Import macht

Primär: Settings → Survey-App importieren (`POST /ingest/run` mit `local_db`).  
Optional Migration: Upload (`POST /ingest/upload`) oder `local_files`:

1. CSV parsen (Semikolon oder Komma, Windows-1252 / UTF-8).
2. Personen deckeln: die ersten `IMPORT_PATIENT_LIMIT` Personen (aktuell 90), jeweils mit **allen** ihren Messzeitpunkten.
3. Pro Person einen Patienten anlegen oder aktualisieren (`pt-csv-{ID}`), `external_ref` = ursprüngliche ID.
4. Pro Zeile eine abgeschlossene `SurveySession` mit Antworten und berechneten Kennzahlen.
5. PDFs wie in document-cration schreiben:
   - je Messzeitpunkt `befragung-mz-N.pdf`, `gesundheitsstatus-mz-N.pdf`, `screening-mz-N.pdf`
   - einmal `zusammenfassung.pdf` über alle Befragungen der Person
6. Schlüssel in `patient.profile.reports` und `patient.profile.zusammenfassung` speichern.
7. Graph-Knoten upserten (`storage.graph.upsert_patient_node`).
8. Befragungs-Texte einbetten und in den Vector-Store schreiben.

Relevante Module: `prom_api/ingest/cases.py`, `pdf_export.py`, `gi_ps_pdf.py`, `runner.py`.

## Wie eine Chat-Antwort entsteht

Endpoint: `POST /chat` in `prom_api/routes/chat.py`.

### 1. Frage entgegennehmen

Die UI sendet `{ "message": "…" }`. Die Konversation wird gespeichert; die Antwort hängt nicht an einem vorab gerenderten Bericht.

### 2. Embedding

Die Frage wird mit dem konfigurierten Embedder (Docker: Ollama `qwen3-embedding:4b`) in einen Vektor übersetzt. Ohne laufendes Ollama bricht die Suche ab bzw. liefert eine klare Fehlermeldung.

### 3. Patientenbezug schärfen

`prom_api/chat_focus.py` erkennt Nennungen wie „Patient 1“ oder `pt-csv-1`.  
Ist eine Nummer genannt, sucht die Vektorsuche **nur** in Dokumenten mit dieser `patient_id`. So wird Patient 1 nicht durch einen semantisch ähnlichen Patient 14 ersetzt.

### 4. Kontext bauen

Reihenfolge der Kontextblöcke für das LLM:

1. **Zusammenfassung** der genannten Person(en) – immer, wenn eine Person erkannt wurde  
   (Stammdaten, Diagnosen, Kennzahlen aller Messzeitpunkte, Verweis auf `zusammenfassung.pdf`)
2. Treffer aus dem Vector-Store (Befragungstexte / Kennzahlentexte)
3. Falls keine Treffer: Fallback aus den gespeicherten Surveys dieser Person

Das ist **kein** Auslesen der PDF-Bytes in den Prompt. Der Textüberblick kommt aus Patienten- und Survey-JSON; die PDF bleibt die nachvollziehbare Quelle zum Öffnen.

### 5. LLM-Antwort

Systemprompt (`ASSIST_SYSTEM_PROMPT` in `ollama_client.py`):

- Interpretation von PROM-Kontext für Fachpersonal
- keine Diagnose / Verordnung / Notfallentscheidung
- nur bereitgestellte Kontextausschnitte, keine erfundenen Messwerte
- Antwort als Markdown (Überschrift, kurze Absätze/Liste, Kennzahlen fett)

User-Nachricht an das Modell: Frage + Kontextblöcke (+ Hinweis „ausschließlich Patient N“, wenn genannt).  
Chat-Modell lokal: Ollama `qwen2.5:latest` (über Compose-Env).

### 6. Quellen

Aus denselben Treffern entstehen Citations mit Titel, Snippet und Link, z. B.:

- `Patient 1 · Zusammenfassung` → `GET /graph/patients/pt-csv-1/documents/zusammenfassung.pdf`
- `Patient 1 · Messzeitpunkt 2 · Befragung` → `…/befragung-mz-2.pdf`

Die Chat-UI lädt das PDF mit Bearer-Token und öffnet es. Später geplant: signierte S3-URL (siehe `verbesserungen.md`).

### 7. Frontend

`apps-chat-web` rendert die Assistant-Antwort mit `react-markdown` (HTML aus dem Modell wird nicht ausgeführt). Nutzertext bleibt Plaintext.

## Knowledge Graph: was schon befüllt ist

Nächster Ausbau (Neo4j + Chat-Kontext): [`knowledge-graph-plan.md`](knowledge-graph-plan.md).

| Store | Docker-Profil `full` | Wird beim Import befüllt? | Nutzung heute |
|---|---|---|---|
| Lokaler Graph `/data/graph/patients.json` | ja (über API-Volume) | **ja** | `GET /graph/similar`, Patientenähnlichkeit |
| Neo4j | Container startet | **nein** | Config `storage.graph.strategy: local` |
| Qdrant | Container startet | **nein** | Config `storage.vector.strategy: local` |
| Postgres `prom` | Container startet | **nein** (API schreibt lokal) | optional für späteren Strategy-Wechsel |

Der lokale Graph speichert pro Patient u. a. Alter, Geschlecht, Diagnosen, Medikamente, `external_ref`.  
Der Chat-Antworttext kommt **nicht** aus dem Graph, sondern aus RAG + LLM. Der Graph dient der Patientenakte und der Ähnlichkeitssuche.

## Was die Antwort *nicht* ist

- Kein festes JSON-Template, das 1:1 als Antwort ausgegeben wird
- Kein reines Auslesen von `index.json` aus document-cration
- Kein Neo4j-Cypher-Ergebnis als Chat-Text
- Kein PDF-OCR; die Zusammenfassung im Prompt ist ein aus Surveys gebauter Überblick plus PDF-Link

## Wichtige Dateien

| Datei | Inhalt |
|---|---|
| `apps-api/src/prom_api/routes/chat.py` | Chat-Endpoint, Orchestrierung |
| `apps-api/src/prom_api/chat_focus.py` | Patienten-Erkennung, Zusammenfassung, Citations |
| `apps-api/src/prom_api/ollama_client.py` | Embeddings, Chat, Systemprompt |
| `apps-api/src/prom_api/ingest/runner.py` | Upload / Ingest-Pipeline |
| `apps-api/src/prom_api/ingest/gi_ps_pdf.py` | Original-gi-ps-PDF-Renderer |
| `apps-chat-web/src/pages/ChatPage.tsx` | UI, Quellen öffnen |
| `apps-chat-web/src/pages/MarkdownReply.tsx` | Markdown-Darstellung |
| `configs/api.docker.yaml` | local storage, `rag.top_k` |
| `verbesserungen.md` | offene Punkte (Therapie-Vorschläge, S3-URLs) |

## Kurzablauf „wie steht es um Patient 1?“

1. Erkennung: externe Nummer `1` → Patient `pt-csv-1`
2. Vektorsuche nur für `pt-csv-1`
3. Kontext: zuerst Zusammenfassungsüberblick, dann passende Befragungsausschnitte
4. LLM schreibt Markdown nur zu Patient 1
5. Quellenliste beginnt mit `zusammenfassung.pdf`, danach Messzeitpunkt-Berichte
