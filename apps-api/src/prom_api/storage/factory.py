from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from prom_api.storage.local import (
    LocalDataStore,
    LocalDocumentStore,
    LocalGraphStore,
    LocalVectorStore,
)


@dataclass
class StorageBundle:
    data: Any
    vector: Any
    graph: Any
    documents: Any
    meta: dict[str, str]


def _resolve_path(cfg: dict[str, Any], root: Path) -> Path:
    raw = cfg.get("local", {}).get("path") or str(root)
    path = Path(raw)
    if not path.is_absolute():
        path = Path.cwd() / path
    return path


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default)


def build_storage(storage_cfg: dict[str, Any]) -> StorageBundle:
    root_raw = storage_cfg.get("root") or os.getenv("DATA_ROOT") or "./data"
    root = Path(str(root_raw))
    if not root.is_absolute():
        root = Path.cwd() / root
    root.mkdir(parents=True, exist_ok=True)

    data_cfg = storage_cfg.get("data", {"strategy": "local"})
    vector_cfg = storage_cfg.get("vector", {"strategy": "local"})
    graph_cfg = storage_cfg.get("graph", {"strategy": "local"})
    docs_cfg = storage_cfg.get("documents", {"strategy": "local"})

    data_strategy = data_cfg.get("strategy", "local")
    data: Any
    if data_strategy == "postgres":
        from prom_api.storage.postgres import PostgresDataStore

        url = _env(data_cfg.get("postgres", {}).get("url_env", "DATABASE_URL"))
        data = PostgresDataStore(url)
    else:
        data = LocalDataStore(_resolve_path(data_cfg, root / "db"))

    vector_strategy = vector_cfg.get("strategy", "local")
    data_v: Any
    if vector_strategy == "qdrant":
        from prom_api.storage.qdrant_store import QdrantVectorStore

        q = vector_cfg.get("qdrant", {})
        data_v = QdrantVectorStore(
            url=_env(q.get("url_env", "QDRANT_URL"), "http://localhost:6333"),
            collection=q.get("collection", "gi_ps_prom"),
        )
    else:
        data_v = LocalVectorStore(_resolve_path(vector_cfg, root / "vectors"))

    graph_strategy = graph_cfg.get("strategy", "local")
    data_g: Any
    if graph_strategy == "neo4j":
        from prom_api.storage.neo4j_store import Neo4jGraphStore

        n = graph_cfg.get("neo4j", {})
        data_g = Neo4jGraphStore(
            bolt_url=_env(n.get("bolt_url_env", "NEO4J_BOLT_URL"), "bolt://localhost:7687"),
            user=_env(n.get("user_env", "NEO4J_USER"), "neo4j"),
            password=_env(n.get("password_env", "NEO4J_PASSWORD"), "neo4j"),
        )
    else:
        data_g = LocalGraphStore(_resolve_path(graph_cfg, root / "graph"))

    docs_strategy = docs_cfg.get("strategy", "local")
    docs: Any
    if docs_strategy == "s3":
        from prom_api.storage.s3_store import S3DocumentStore

        s = docs_cfg.get("s3", {})
        docs = S3DocumentStore(
            bucket=_env(s.get("bucket_env", "S3_BUCKET"), "prom"),
            endpoint=_env(s.get("endpoint_env", "S3_ENDPOINT")) or None,
            prefix=s.get("prefix", "prom"),
        )
    else:
        docs = LocalDocumentStore(_resolve_path(docs_cfg, root / "documents"))

    return StorageBundle(
        data=data,
        vector=data_v,
        graph=data_g,
        documents=docs,
        meta={
            "data": data_strategy,
            "vector": vector_strategy,
            "graph": graph_strategy,
            "documents": docs_strategy,
        },
    )
