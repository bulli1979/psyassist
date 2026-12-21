from __future__ import annotations

import httpx

from prom_api.ollama_client import OllamaClient, OllamaEmbedder, build_rag_messages


class _FakeTransport(httpx.BaseTransport):
    def __init__(self, handler):
        self._handler = handler

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        return self._handler(request)


def test_build_rag_messages_has_assist_rules():
    msgs = build_rag_messages("Wie ist die Fatigue?", ["funktion_t: 45"])
    assert msgs[0]["role"] == "system"
    assert "Keine Diagnose" in msgs[0]["content"]
    assert "Fatigue" in msgs[1]["content"]
    assert "funktion_t" in msgs[1]["content"]


def test_ollama_embedder_batches(monkeypatch):
    calls: list[list[str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/embed"
        import json

        body = json.loads(request.content.decode())
        inp = body["input"]
        texts = inp if isinstance(inp, list) else [inp]
        calls.append(texts)
        return httpx.Response(
            200,
            json={"embeddings": [[0.3, 0.4] for _ in texts]},
        )

    client = OllamaClient(base_url="http://ollama.test")
    # httpx.Client wird intern neu gebaut — monkeypatch über transport-Injection:
    real_client_init = httpx.Client.__init__

    def patched_init(self, *args, **kwargs):
        kwargs["transport"] = _FakeTransport(handler)
        kwargs.pop("proxy", None)
        return real_client_init(self, *args, **kwargs)

    monkeypatch.setattr(httpx.Client, "__init__", patched_init)
    emb = OllamaEmbedder(model_id="qwen3-embedding:4b", client=client, dim=2)
    vecs = emb.embed_documents(["a", "b", "c"])
    assert len(vecs) == 3
    assert abs(sum(v * v for v in vecs[0]) - 1.0) < 1e-6
    assert calls and sum(len(c) for c in calls) == 3
