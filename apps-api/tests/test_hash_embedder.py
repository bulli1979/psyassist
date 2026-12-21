import math

from prom_api.embeddings import HashEmbedder, build_embedder


def test_hash_embedder_is_stable_and_normalized():
    embedder = HashEmbedder(dim=16)
    first = embedder.embed_query("Schmerz")
    again = embedder.embed_documents(["Schmerz"])[0]
    assert first == again
    assert len(first) == 16
    assert math.isclose(math.sqrt(sum(value * value for value in first)), 1.0, rel_tol=1e-6)


def test_hash_provider_does_not_load_a_model(monkeypatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "hash")
    monkeypatch.setenv("EMBEDDING_DIM", "8")
    embedder = build_embedder({})
    assert embedder.model_id == "hash"
    assert len(embedder.embed_query("Test")) == 8
