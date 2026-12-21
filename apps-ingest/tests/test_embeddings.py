from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from embeddings import HashEmbedder, build_embedder  # noqa: E402


def test_hash_embedder_dim_and_norm():
    e = HashEmbedder(dim=64)
    v = e.embed_query("Schmerz und Fatigue")
    assert len(v) == 64
    norm = sum(x * x for x in v) ** 0.5
    assert abs(norm - 1.0) < 1e-5


def test_build_embedder_hash(monkeypatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "hash")
    monkeypatch.setenv("EMBEDDING_DIM", "32")
    e = build_embedder({})
    assert e.dim == 32
    docs = e.embed_documents(["a", "b"])
    assert len(docs) == 2
    assert docs[0] != docs[1]
