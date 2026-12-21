from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from prom_api.embeddings import Embedder, get_embedder
from prom_api.ingest.local_db import completed_sessions_to_documents
from prom_api.storage import StorageBundle


def default_ingest_settings() -> dict[str, Any]:
    return {
        "embedding": {
            "provider": os.getenv("EMBEDDING_PROVIDER", "ollama"),
            "model": os.getenv("EMBEDDING_MODEL", "qwen3-embedding:4b"),
        },
        "sources": {
            "local_db": {
                "enabled": True,
            },
            "local_files": {
                "enabled": False,
                "watch_dir": os.getenv("INGEST_WATCH_DIR", "./ingest-in"),
                "survey_id": os.getenv("INGEST_CSV_SURVEY_ID", "csv"),
            },
        },
    }


def merge_ingest_settings(stored: dict[str, Any] | None) -> dict[str, Any]:
    base = default_ingest_settings()
    if not stored:
        return base
    out = {**base, **stored}
    out["embedding"] = {**base["embedding"], **(stored.get("embedding") or {})}
    sources = dict(base["sources"])
    for key, val in (stored.get("sources") or {}).items():
        if key == "limesurvey":
            # Legacy-Schlüssel aus gespeicherten Settings verwerfen
            continue
        sources[key] = {**sources.get(key, {}), **(val or {})}
    out["sources"] = sources
    return out


def redact_ingest_settings(cfg: dict[str, Any]) -> dict[str, Any]:
    import copy

    return copy.deepcopy(cfg)


def upsert_documents(
    storage: StorageBundle,
    embedder: Embedder,
    documents: list[dict[str, Any]],
) -> int:
    if not documents:
        return 0
    texts = [str(d["text"]) for d in documents]
    vectors = embedder.embed_documents(texts)
    for doc, vector in zip(documents, vectors, strict=True):
        payload = {k: v for k, v in doc.items() if k != "text"}
        payload["text"] = doc["text"]
        payload["embedding_model"] = embedder.model_id
        storage.vector.upsert(str(doc["id"]), vector, payload)
    return len(documents)


def run_local_db(storage: StorageBundle, embedder: Embedder, cfg: dict[str, Any]) -> dict[str, Any]:
    local = cfg.get("sources", {}).get("local_db") or {}
    if not local.get("enabled", True):
        return {"source": "local_db", "status": "skipped", "reason": "disabled"}
    docs = completed_sessions_to_documents(storage)
    n = upsert_documents(storage, embedder, docs)
    return {"source": "local_db", "status": "ok", "sessions": len(docs), "upserted": n}


def _stage_cases(
    storage: StorageBundle,
    rows: list[dict[str, Any]],
    docs: list[dict[str, Any]],
    *,
    source: str,
    batch: str,
) -> dict[str, int]:
    """Patienten, Befragungen, PDFs. Der Aufrufer indexiert danach die RAG-Vektoren."""
    from prom_api.ingest.cases import attach_case_links, import_response_cases
    from prom_api.ingest.pdf_export import write_case_pdfs

    stats = import_response_cases(storage, rows, source=source, batch=batch)
    pdfs = write_case_pdfs(storage, rows, stats["links"])
    attach_case_links(docs, stats["links"])
    return {
        "patients": int(stats["patients"]),
        "surveys": int(stats["surveys"]),
        "pdfs": int(pdfs),
    }


def run_local_files(
    storage: StorageBundle, embedder: Embedder, cfg: dict[str, Any]
) -> dict[str, Any]:
    """Lokaler Datei-Ingest: CSV (Excel→CSV) und JSON in watch_dir."""
    lf = cfg.get("sources", {}).get("local_files") or {}
    if not lf.get("enabled"):
        return {
            "source": "local_files",
            "status": "skipped",
            "reason": "disabled",
        }
    watch = Path(lf.get("watch_dir") or os.getenv("INGEST_WATCH_DIR") or "./ingest-in")
    if not watch.is_dir():
        return {"source": "local_files", "status": "error", "reason": f"watch_dir fehlt: {watch}"}

    import json

    docs: list[dict[str, Any]] = []
    csv_files = sorted(watch.glob("*.csv"))
    json_files = sorted(watch.glob("*.json"))
    survey_id = str(lf.get("survey_id") or "csv")
    errors: list[str] = []

    patients = 0
    survey_rows = 0
    for path in csv_files:
        try:
            from prom_api.ingest.cases import cap_import_rows
            from prom_api.ingest.csv_import import (
                documents_from_responses,
                load_csv_responses,
                safe_id_part,
            )

            limited, _truncated = cap_import_rows(load_csv_responses(path))
            file_docs = documents_from_responses(path.name, limited, survey_id=survey_id)
            for doc in file_docs:
                doc["source"] = "local_files"
            staged = _stage_cases(
                storage,
                limited,
                file_docs,
                source="csv",
                batch=safe_id_part(path.stem),
            )
            docs.extend(file_docs)
            patients += int(staged["patients"])
            survey_rows += int(staged["surveys"])
        except Exception as e:  # noqa: BLE001 — Dateifehler nicht den ganzen Lauf stoppen
            errors.append(f"{path.name}: {e}")

    for path in json_files:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            errors.append(f"{path.name}: {e}")
            continue
        items = data if isinstance(data, list) else data.get("items") or data.get("documents") or []
        for i, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            text = str(item.get("text") or item.get("summary") or "").strip()
            if not text:
                continue
            pid = str(item.get("id") or item.get("patient_number") or f"{path.stem}-{i}")
            docs.append(
                {
                    "id": f"file-{pid}",
                    "text": text,
                    "source": "local_files",
                    "file": path.name,
                    "lang": item.get("lang") or "de",
                }
            )

    n = upsert_documents(storage, embedder, docs)
    result: dict[str, Any] = {
        "source": "local_files",
        "status": "ok" if not errors else ("ok_partial" if n else "error"),
        "watch_dir": str(watch),
        "csv_files": len(csv_files),
        "json_files": len(json_files),
        "upserted": n,
        "patients": patients,
        "surveys": survey_rows,
    }
    if errors:
        result["errors"] = errors
    return result


def ingest_uploaded_file(
    storage: StorageBundle,
    *,
    filename: str,
    content: bytes,
    ingest_cfg: dict[str, Any] | None = None,
    embedder: Embedder | None = None,
) -> dict[str, Any]:
    """CSV: Patienten, Befragungen, PDFs, danach RAG. Höchstens IMPORT_PATIENT_LIMIT Personen."""
    import json

    from prom_api.embeddings import build_embedder
    from prom_api.ingest.cases import IMPORT_PATIENT_LIMIT

    cfg = merge_ingest_settings(ingest_cfg)
    emb = embedder or build_embedder(cfg.get("embedding"))
    name = Path(filename).name
    suffix = Path(name).suffix.lower()
    survey_id = str((cfg.get("sources") or {}).get("local_files", {}).get("survey_id") or "csv")

    patients = 0
    survey_rows = 0
    pdfs = 0
    row_limit = IMPORT_PATIENT_LIMIT
    was_truncated = False
    if suffix == ".csv":
        from prom_api.ingest.cases import cap_import_rows
        from prom_api.ingest.csv_import import (
            decode_csv_bytes,
            documents_from_responses,
            rows_from_csv_text,
            safe_id_part,
        )

        parsed = rows_from_csv_text(decode_csv_bytes(content))
        limited, truncated = cap_import_rows(parsed)
        docs = documents_from_responses(name, limited, survey_id=survey_id)
        staged = _stage_cases(
            storage,
            limited,
            docs,
            source="csv",
            batch=safe_id_part(Path(name).stem or "upload"),
        )
        patients = int(staged["patients"])
        survey_rows = int(staged["surveys"])
        pdfs = int(staged["pdfs"])
        row_limit = IMPORT_PATIENT_LIMIT
        was_truncated = truncated
    elif suffix == ".json":
        data = json.loads(content.decode("utf-8-sig"))
        items = data if isinstance(data, list) else data.get("items") or data.get("documents") or []
        docs = []
        for i, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            text = str(item.get("text") or item.get("summary") or "").strip()
            if not text:
                continue
            pid = str(item.get("id") or item.get("patient_number") or f"{Path(name).stem}-{i}")
            docs.append(
                {
                    "id": f"upload-{pid}",
                    "text": text,
                    "source": "upload",
                    "file": name,
                    "lang": item.get("lang") or "de",
                }
            )
    else:
        return {
            "source": "upload",
            "status": "error",
            "reason": "Nur .csv oder .json erlaubt",
            "file": name,
        }

    n = upsert_documents(storage, emb, docs)
    return {
        "source": "upload",
        "status": "ok",
        "file": name,
        "rows_or_items": len(docs),
        "upserted": n,
        "patients": patients,
        "surveys": survey_rows,
        "pdfs": pdfs,
        "limit": row_limit,
        "truncated": was_truncated,
        "embedding_model": emb.model_id,
        "embedding_dim": emb.dim,
    }


def run_ingest(
    storage: StorageBundle,
    *,
    sources: list[str] | None = None,
    ingest_cfg: dict[str, Any] | None = None,
    embedder: Embedder | None = None,
) -> dict[str, Any]:
    cfg = merge_ingest_settings(ingest_cfg)
    emb = embedder or get_embedder()
    wanted = sources or ["local_db"]
    results = []
    for name in wanted:
        if name == "limesurvey":
            results.append(
                {
                    "source": "limesurvey",
                    "status": "error",
                    "reason": "LimeSurvey wurde entfernt; nutze local_db (Survey-App)",
                }
            )
        elif name == "local_db":
            results.append(run_local_db(storage, emb, cfg))
        elif name == "local_files":
            results.append(run_local_files(storage, emb, cfg))
        else:
            results.append({"source": name, "status": "error", "reason": "unknown source"})
    return {
        "embedding_model": emb.model_id,
        "embedding_dim": emb.dim,
        "results": results,
    }
