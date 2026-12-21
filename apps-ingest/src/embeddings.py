from __future__ import annotations

import hashlib
import math
import os
from typing import Any, Protocol


class Embedder(Protocol):
    dim: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class HashEmbedder:
    """Nur Tests/Smoke ohne GPU — nicht für Klinik-RAG."""

    def __init__(self, dim: int = 1024) -> None:
        self.dim = dim

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        vals = []
        seed = digest
        while len(vals) < self.dim:
            for b in seed:
                vals.append((b / 255.0) * 2.0 - 1.0)
                if len(vals) >= self.dim:
                    break
            seed = hashlib.sha256(seed).digest()
        # L2-norm
        norm = math.sqrt(sum(v * v for v in vals)) or 1.0
        return [v / norm for v in vals]


class SentenceTransformerEmbedder:
    """Lokales HuggingFace-Modell (Default: Qwen3-Embedding-4B)."""

    def __init__(self, model_id: str, device: str | None = None) -> None:
        from sentence_transformers import SentenceTransformer

        kwargs: dict[str, Any] = {"trust_remote_code": True}
        if device:
            kwargs["device"] = device
        self._model = SentenceTransformer(model_id, **kwargs)
        self.dim = int(self._model.get_sentence_embedding_dimension())
        self.model_id = model_id

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        # Dokumente ohne Query-Instruktion (Qwen3-Embedding)
        vecs = self._model.encode(
            texts,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return [v.tolist() for v in vecs]

    def embed_query(self, text: str) -> list[float]:
        # Qwen erwartet englische Instruct-Zeile auch bei deutschen Queries
        instructed = (
            "Instruct: Given a German clinical PROM or patient-report question, "
            f"retrieve relevant passages.\nQuery: {text}"
        )
        vec = self._model.encode(
            [instructed],
            normalize_embeddings=True,
            show_progress_bar=False,
        )[0]
        return vec.tolist()


class OllamaEmbedder:
    """Embedding über lokalen Ollama-Endpunkt (falls Modell dort bereitsteht)."""

    def __init__(self, model: str, base_url: str, dim: int) -> None:
        import httpx

        self.model = model
        self.base_url = base_url.rstrip("/")
        self.dim = dim
        self._httpx = httpx

    def _one(self, text: str) -> list[float]:
        r = self._httpx.post(
            f"{self.base_url}/api/embeddings",
            json={"model": self.model, "prompt": text},
            timeout=120.0,
        )
        r.raise_for_status()
        emb = r.json().get("embedding") or []
        if self.dim and len(emb) != self.dim:
            # dim aus erstem Call übernehmen
            self.dim = len(emb)
        return list(emb)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._one(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._one(
            "Instruct: Given a German clinical PROM or patient-report question, "
            f"retrieve relevant passages.\nQuery: {text}"
        )


def build_embedder(cfg: dict[str, Any]) -> Embedder:
    """
    Config:
      embedding:
        provider: sentence_transformers | ollama | hash
        model: Qwen/Qwen3-Embedding-4B
        dim: 2560   # optional Override / Ollama
        device: cuda  # optional
        ollama_base_url: http://localhost:11434
    """
    emb = cfg.get("embedding") or {}
    provider = (
        os.getenv("EMBEDDING_PROVIDER") or emb.get("provider") or "sentence_transformers"
    ).lower()
    model = os.getenv("EMBEDDING_MODEL") or emb.get("model") or "Qwen/Qwen3-Embedding-4B"
    dim = int(os.getenv("EMBEDDING_DIM") or emb.get("dim") or 2560)
    device = os.getenv("EMBEDDING_DEVICE") or emb.get("device")

    if provider in {"hash", "dummy", "test"}:
        return HashEmbedder(dim=dim)

    if provider == "ollama":
        base = (
            os.getenv("OLLAMA_BASE_URL") or emb.get("ollama_base_url") or "http://localhost:11434"
        )
        return OllamaEmbedder(model=model, base_url=base, dim=dim)

    # Default: sentence-transformers (lokal GPU)
    try:
        return SentenceTransformerEmbedder(model_id=model, device=device)
    except Exception as e:
        if os.getenv("EMBEDDING_ALLOW_HASH_FALLBACK", "").lower() in {"1", "true", "yes"}:
            print(f"embedding fallback hash: {e}", flush=True)
            return HashEmbedder(dim=dim)
        raise RuntimeError(
            f"Embedding-Provider '{provider}' Modell '{model}' nicht ladbar: {e}. "
            "Für Tests EMBEDDING_PROVIDER=hash setzen."
        ) from e
