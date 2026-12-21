# Plan: Knowledge Graph (Neo4j)

Stand: 2026-11-09  
Ziel: den lokalen JSON-Graphen durch einen echten Knowledge Graph ersetzen und ihn schrittweise für Ähnlichkeit **und** Chat-Kontext nutzen — ohne den bestehenden RAG-Pfad zu zerstören.

## Ausgangslage

| Baustein | Heute |
|---|---|
| Persistenz Graph | `storage.graph.strategy: local` → `/data/graph/patients.json` |
| Neo4j | Container im Profil `full`, API schreibt nicht hinein |
| Inhalt | Patienten-Knoten flach (Alter, Geschlecht, Diagnosen-Liste, Medikamente lokal/Neo4j-Adapter teilweise) |
| Nutzung | nur `GET /graph/similar` in der Patientenakte |
| Chat | nur Vektorsuche + LLM; Graph wird nicht befragt |

Laut `APP_PLAN.md` ist Neo4j die Produktiv-Strategie für den Knowledge Graph.

## Zielbild

```text
Import / Survey
    → Patient, Survey, Diagnosen, Medikamente, Messzeitpunkte, Reports
    → Neo4j (strukturierte Relationen)
    → weiterhin Vektorindex (Freitext/RAG)

Chat „Patient 1“ / „ähnlich zu …“
    → Patientenbezug (wie heute)
    → optional Graph-Kontext (Diagnosen, Verlauf, ähnliche Fälle)
    → RAG-Snippets + Zusammenfassung
    → LLM
```

Graph und Vektor ergänzen sich:

- **Graph:** wer hängt womit zusammen (Patient–Diagnose–Messzeitpunkt–Dokument), ähnliche Fälle, gefilterte Kohorten.
- **Vektor:** semantische Textsuche in Befragungsinhalten.

## Modell (erste Version)

Knoten (Labels):

| Label | Schlüssel / Eigenschaften |
|---|---|
| `Patient` | `id`, `external_ref`, `age`, `sex`, `admitted_at`, `discharged_at`, `in_treatment` |
| `Diagnosis` | `code` (z. B. F40.1), optional `label` |
| `Medication` | `name` |
| `Survey` | `uuid`, `messzeitpunkt`, `status`, `completed_at` |
| `Document` | `key`, `kind` (`zusammenfassung` / `befragung` / …) |

Relationen:

```text
(Patient)-[:HAS_DIAGNOSIS]->(Diagnosis)
(Patient)-[:TAKES]->(Medication)
(Patient)-[:HAS_SURVEY]->(Survey)
(Survey)-[:HAS_DOCUMENT]->(Document)
(Patient)-[:HAS_SUMMARY]->(Document)   # zusammenfassung.pdf
```

Später möglich (nicht Phase 1): `SIMILAR_TO` vorberechnet, ICD-Hierarchie, Station/Setting.

## Phasen

### Phase 0 — Vorbereitung (kurz)

- Neo4j-Treiber in `apps-api` Dependencies (`neo4j`).
- Compose: Healthcheck/Credentials bleiben; Passwort nur aus Env.
- Config-Schalter dokumentieren: `storage.graph.strategy: neo4j` vs. `local`.
- Migrations-/Seed-Skript: bestehende lokale Patienten einmal nach Neo4j spiegeln (oder: Re-Import CSV).

**Akzeptanz:** API startet mit `strategy: neo4j` gegen `prom-neo4j-1`.

### Phase 1 — Neo4j als Graph-Backend (Parity)

Ziel: gleiche Funktionen wie lokal, aber in Neo4j.

1. `Neo4jGraphStore` erweitern:
   - Diagnosen als eigene Knoten + `HAS_DIAGNOSIS` (nicht nur Array-Property).
   - Surveys und Document-Keys beim Import/Upsert mitschreiben.
   - `similar()` weiter über Diagnose-Überlapp + Alter + Geschlecht (wie heute).
2. Import (`cases.py` / Survey-Complete): nach Patient-Upsert auch Survey-/Dokument-Relationen.
3. Docker-Config: optional Profil oder `api.docker.yaml` auf `neo4j` umstellen (lokal per Env überschreibbar).
4. Fallback: `strategy: local` bleibt für Tests ohne Neo4j.

**Akzeptanz:**

- CSV-Import füllt Neo4j.
- Patientenakte „ähnliche Patienten“ liefert dieselben/ähnlich sinnvollen Treffer wie lokal.
- Browser Neo4j (`7474`) zeigt Patient–Diagnose–Survey-Kanten.

### Phase 2 — Graph im Chat (Grounding)

Ziel: bei benanntem Patienten Graph-Fakten **zusätzlich** zum RAG in den Prompt legen.

1. Neuer Helper z. B. `graph_context_for_patient(patient_id)`:
   - Diagnosen, Medikamente, Anzahl/Messzeitpunkte der Surveys, Summary-Dokument-Key.
   - optional Top-N ähnliche Patienten (nur Metadaten, keine fremden Freitexte ohne Filter).
2. `chat.py`: nach `resolve_named_patients` Graph-Block vor/neben Zusammenfassung einfügen.
3. Citations: Graph bleibt erklärbar („Stammdaten/Graph“), PDFs weiter als Dokumentquellen.
4. Systemprompt: Graph-Fakten und RAG-Snippets klar trennen; keine erfundenen Kanten.

**Akzeptanz:**

- Frage „wie steht es um Patient 1?“ enthält Graph-Überblick + Zusammenfassung + RAG.
- Ohne Neo4j (local) verhält sich Chat wie heute (kein harter Bruch).

### Phase 3 — Graph-gestützte Fragen (optional, Thesis-Mehrwert)

Beispiele:

- „Welche Patienten mit F33.1 und ≥3 Messzeitpunkten sind in Behandlung?“
- „Zeig ähnliche Fälle zu Patient 14 mit Dokument-Links.“

Umsetzung:

- Kleine Query-Schicht (parametrisierte Cypher-Templates, **kein** freies Cypher vom LLM).
- Intent-Erkennung grob (Diagnosecode, in_treatment, Messzeitpunkt-Anzahl) oder strukturierte Tools.
- Antwort: Liste + Links; Details weiter über RAG/Zusammenfassung.

**Akzeptanz:** 2–3 Demo-Fragen mit festen Templates, Tests mit Fixture-Graph.

### Phase 4 — Qualität / Betrieb

- Indizes in Neo4j: `Patient.id`, `Diagnosis.code`, `Survey.uuid`, `Document.key`.
- Lösch-Skript (Importlauf löschen) um Neo4j-Clear ergänzen (`MATCH (n) DETACH DELETE n` nur Dev).
- Doku: `docs/chat-rag.md` + dieser Plan; USB-README: Neo4j-Volume Hinweis.
- Kriterien für Ähnlichkeit verfeinern (ICD-Präfix, Altersfenster) — siehe offene Punkte in `APP_PLAN.md`.

## Was wir bewusst nicht tun (zuerst)

- LLM frei Cypher generieren lassen (Injection/Halluzination).
- Graph als Ersatz für Embeddings (Freitext bleibt Vektor).
- Sofort Postgres+Qdrant+Neo4j alles produktiv schalten — Graph zuerst, Rest Strategy-Pattern später.

## Reihenfolge der Umsetzung (empfohlen)

1. Phase 0 + 1 (Neo4j befüllen, Similar über Neo4j)  
2. Phase 2 (Chat bekommt Graph-Kontext)  
3. Phase 3 nur wenn Demo/Thesis das braucht  
4. Phase 4 parallel zu 1–2

## Betroffene Dateien (Orientierung)

| Bereich | Dateien |
|---|---|
| Store | `apps-api/src/prom_api/storage/neo4j_store.py`, `deps.py`, `protocols.py` |
| Import | `ingest/cases.py`, ggf. Survey-Complete-Route |
| Chat | `routes/chat.py`, `chat_focus.py` |
| Config | `configs/api.docker.yaml`, `compose.env` / Example |
| UI | Patientenakte Similar bleibt; Chat nur indirekt besserer Kontext |
| Docs | `docs/chat-rag.md`, `deploy/README.md` (Löschen inkl. Neo4j) |

## Erfolg für die Arbeit

Nach Phase 1–2 kann man klar sagen:

1. PROM-Daten liegen strukturiert im Knowledge Graph (Neo4j).  
2. Ähnliche Patienten kommen aus dem Graph.  
3. Der Chat nutzt Graph + RAG + PDF-Zusammenfassung gegründet — nicht nur Embedding-Ähnlichkeit.
