from __future__ import annotations

import hashlib
import math
import os
from functools import lru_cache
from typing import Any, Protocol

from prom_api.config import get_settings


class Embedder(Protocol):
    dim: int
    model_id: str

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


_QUERY_INSTRUCT = (
    "Instruct: Given a German clinical PROM or patient-report question, "
    "retrieve relevant passages.\nQuery: {query}"
)


class HashEmbedder:
    def __init__(self, dim: int = 1024, model_id: str = "hash") -> None:
        self.dim = dim
        self.model_id = model_id

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        vals: list[float] = []
        seed = digest
        while len(vals) < self.dim:
            for b in seed:
                vals.append((b / 255.0) * 2.0 - 1.0)
                if len(vals) >= self.dim:
                    break
            seed = hashlib.sha256(seed).digest()
        norm = math.sqrt(sum(v * v for v in vals)) or 1.0
        return [v / norm for v in vals]


class SentenceTransformerEmbedder:
    def __init__(self, model_id: str, device: str | None = None) -> None:
        from sentence_transformers import SentenceTransformer

        kwargs: dict[str, Any] = {"trust_remote_code": True}
        if device:
            kwargs["device"] = device
        self._model = SentenceTransformer(model_id, **kwargs)
        self.dim = int(self._model.get_sentence_embedding_dimension())
        self.model_id = model_id

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vecs = self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return [v.tolist() for v in vecs]

    def embed_query(self, text: str) -> list[float]:
        instructed = _QUERY_INSTRUCT.format(query=text)
        vec = self._model.encode(
            [instructed],
            normalize_embeddings=True,
            show_progress_bar=False,
        )[0]
        return vec.tolist()


def _embedding_cfg() -> dict[str, Any]:
    settings = get_settings()
    stored: dict[str, Any] = {}
    try:
        from prom_api.deps import get_storage

        stored = get_storage().data.get_app_settings().get("ingest", {}).get("embedding") or {}
    except Exception:
        stored = {}
    file_cfg = (
        settings.raw.get("embedding") or settings.raw.get("ingest", {}).get("embedding") or {}
    )
    return {**file_cfg, **stored}


def _hash_fallback_allowed() -> bool:
    # Lokal/Docker ohne ML-Deps: Default an; explizit abschalten mit =0
    raw = os.getenv("EMBEDDING_ALLOW_HASH_FALLBACK", "1").lower()
    return raw in {"1", "true", "yes"}


def build_embedder(cfg: dict[str, Any] | None = None) -> Embedder:
    emb = cfg if cfg is not None else _embedding_cfg()
    provider = (
        os.getenv("EMBEDDING_PROVIDER") or emb.get("provider") or "sentence_transformers"
    ).lower()
    model = os.getenv("EMBEDDING_MODEL") or emb.get("model") or "Qwen/Qwen3-Embedding-4B"
    dim_raw = os.getenv("EMBEDDING_DIM") or emb.get("dim")
    dim = int(dim_raw) if dim_raw not in (None, "") else 2560
    device = os.getenv("EMBEDDING_DEVICE") or emb.get("device")

    if provider in {"hash", "dummy", "test"}:
        return HashEmbedder(dim=dim, model_id="hash")

    if provider in {"ollama", "ollama_embed"}:
        from prom_api.ollama_client import OllamaEmbedder

        # Ollama qwen3-embedding:4b → native 2560; dim-Hint nur wenn explizit gesetzt
        hint = int(dim_raw) if dim_raw not in (None, "") and os.getenv("EMBEDDING_DIM") else None
        ollama_model = (
            model if ":" in model or model.startswith("qwen3-embedding") else "qwen3-embedding:4b"
        )
        if model.startswith("Qwen/"):
            # HF-Name → Ollama-Tag
            ollama_model = (
                "qwen3-embedding:4b" if "4B" in model or "4b" in model else "qwen3-embedding:4b"
            )
        return OllamaEmbedder(model_id=ollama_model, dim=hint)

    try:
        return SentenceTransformerEmbedder(model_id=model, device=device)
    except Exception as e:
        # Ohne sentence_transformers/Torch (typisch slim Docker) → Hash, damit Ingest/Chat laufen
        missing_dep = isinstance(e, ImportError) or "No module named" in str(e)
        if missing_dep or _hash_fallback_allowed():
            return HashEmbedder(dim=dim, model_id="hash-fallback")
        raise RuntimeError(
            f"Embedding-Modell '{model}' nicht ladbar: {e}. "
            "EMBEDDING_PROVIDER=ollama|hash setzen oder sentence_transformers installieren."
        ) from e


@lru_cache
def get_embedder() -> Embedder:
    return build_embedder()


def reset_embedder() -> None:
    get_embedder.cache_clear()
