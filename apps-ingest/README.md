# apps-ingest

Open-Source-Worker: beobachtet Dateien, erzeugt Embeddings und schreibt sie in den Vektorstore.

Er hat keinen HTTP-Port und läuft als Batch oder Watcher. Im Normalbetrieb ist der wichtigere Weg der Ingest über die API (`apps-api`, `/ingest`) aus abgeschlossenen Survey-Sessions. Dieser Worker bleibt für optionale Dateiablagen.

## Lizenz

Dieses Projekt steht unter der [Apache License 2.0](LICENSE): freie Nutzung, Änderung und Weitergabe (auch kommerziell), unter den Bedingungen der Lizenz („AS IS“, ohne Gewähr).

Die Laufzeit-Quelle für PROM-Daten ist die Survey-App bzw. `local_db`. CSV dient nur noch Migration und Demo. Die frühere LimeSurvey-RemoteControl-Anbindung ist entfernt.

## Embedding

Für Deutsch auf lokaler GPU eignet sich `Qwen/Qwen3-Embedding-4B`. Eine Alternative ist `BAAI/bge-m3`. In CI und Tests setzen Sie `EMBEDDING_PROVIDER=hash`.

```powershell
pip install -r requirements-embeddings.txt
```

## Lokal starten

```powershell
$env:INGEST_CONFIG='ingest.example.yaml'
$env:WATCH_DIR='.\ingest-in'
$env:VECTOR_OUT='.\data\vectors'
$env:EMBEDDING_PROVIDER='hash'
$env:INGEST_ONCE='1'
python src\ingest.py
```

## Tests

```powershell
.\.venv\Scripts\python -m pytest
```

## Docker

```powershell
docker build -t apps-ingest .
docker run `
  -e EMBEDDING_PROVIDER=hash `
  -e INGEST_CONFIG=/config/ingest.yaml `
  apps-ingest
```

Steuerung u. a. über `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL` und optional `EMBEDDING_DEVICE=cuda`.

## Verwandte Repositories

- `apps-api` (primärer Ingest über `/ingest`)
- `apps-settings-web` (Admin-UI für Ingest)
