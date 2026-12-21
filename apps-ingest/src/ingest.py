from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

import httpx
import yaml

from embeddings import Embedder, build_embedder


def load_cfg() -> dict:
    path = os.getenv("INGEST_CONFIG", "/config/ingest.yaml")
    if Path(path).is_file():
        with open(path, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {
        "api_base_url": os.getenv("API_BASE_URL", "http://localhost:8080"),
        "watch_dir": os.getenv("WATCH_DIR", "./ingest-in"),
        "embedding": {
            "provider": os.getenv("EMBEDDING_PROVIDER", "sentence_transformers"),
            "model": os.getenv("EMBEDDING_MODEL", "Qwen/Qwen3-Embedding-4B"),
        },
    }


def _items_from_file(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    return list(data.get("items") or data.get("documents") or [])


def ingest_index(path: Path, cfg: dict, embedder: Embedder) -> int:
    """Embedding + Schreiben in lokalen Vector-Index (oder später Qdrant via API)."""
    items = _items_from_file(path)
    prepared: list[tuple[str, str, dict[str, Any]]] = []
    for item in items:
        pid = str(item.get("id") or item.get("patient_number") or f"{path.stem}-{len(prepared)}")
        text = str(item.get("text") or item.get("summary") or "").strip()
        if not text:
            continue
        prepared.append(
            (
                pid,
                text,
                {
                    "text": text,
                    "patient_number": item.get("patient_number"),
                    "pdf_ref": item.get("pdf_ref"),
                    "source": str(path.name),
                    "lang": item.get("lang") or "de",
                },
            )
        )
    if not prepared:
        return 0

    vectors = embedder.embed_documents([t for _, t, _ in prepared])
    out_dir = Path(os.getenv("VECTOR_OUT", "./data/vectors"))
    out_dir.mkdir(parents=True, exist_ok=True)
    index_path = out_dir / "index.json"
    index: dict[str, Any] = {"points": {}, "meta": {}}
    if index_path.exists():
        index = json.loads(index_path.read_text(encoding="utf-8"))

    model_name = getattr(embedder, "model_id", None) or cfg.get("embedding", {}).get("model")
    index["meta"] = {
        "embedding_model": model_name,
        "embedding_dim": embedder.dim,
        "provider": (cfg.get("embedding") or {}).get("provider"),
        "updated_from": path.name,
    }

    for (pid, _text, payload), vector in zip(prepared, vectors, strict=True):
        index.setdefault("points", {})[pid] = {
            "vector": vector,
            "payload": payload,
        }

    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")

    api = cfg.get("api_base_url")
    if api:
        try:
            httpx.get(f"{api.rstrip('/')}/health", timeout=5.0)
        except Exception:
            pass
    return len(prepared)


def main() -> None:
    cfg = load_cfg()
    embedder = build_embedder(cfg)
    print(
        f"ingest embedder dim={embedder.dim} "
        f"model={getattr(embedder, 'model_id', cfg.get('embedding', {}).get('model'))}",
        flush=True,
    )

    watch = Path(cfg.get("watch_dir") or "./ingest-in")
    watch.mkdir(parents=True, exist_ok=True)
    processed = watch / ".processed"
    processed.mkdir(exist_ok=True)
    print(f"ingest watching {watch.resolve()}", flush=True)

    once = os.getenv("INGEST_ONCE", "").lower() in {"1", "true", "yes"}
    while True:
        for path in sorted(watch.glob("*.json")):
            marker = processed / path.name
            if marker.exists() and marker.stat().st_mtime >= path.stat().st_mtime:
                continue
            n = ingest_index(path, cfg, embedder)
            marker.write_text(f"ok:{n}\n", encoding="utf-8")
            print(f"ingested {path.name}: {n} points", flush=True)
        if once:
            break
        time.sleep(float(os.getenv("INGEST_POLL_SECONDS", "5")))


if __name__ == "__main__":
    main()
