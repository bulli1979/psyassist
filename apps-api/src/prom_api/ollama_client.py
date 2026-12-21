"""Ollama-Anbindung für Embeddings und Chat (lokal / host.docker.internal)."""

from __future__ import annotations

import math
import os
from typing import Any

import httpx

_DEFAULT_BASE = "http://127.0.0.1:11434"
_QUERY_INSTRUCT = (
    "Instruct: Given a German clinical PROM or patient-report question, "
    "retrieve relevant passages.\nQuery: {query}"
)

ASSIST_SYSTEM_PROMPT = """Du bist ein Assistenzsystem für Fachpersonal zu PROM-Daten
(Patient-Reported Outcome Measures) in der Klinik.

Regeln:
- Nur Unterstützung bei der Interpretation von PROM-/Fragebogen-Kontext.
- Keine Diagnose stellen, keine Therapie verordnen, keine Notfallentscheidungen treffen.
- Wenn der Kontext unzureichend ist, sag das klar und schlage vor, was fehlt.
- Antworte auf Deutsch, präzise und nachvollziehbar.
- Beziehe dich auf die bereitgestellten Kontextausschnitte; erfinde keine Messwerte.
- Schreibe Markdown und kein HTML: eine Überschrift, kurze Absätze oder eine Liste.
- Kennzahlen fett, zum Beispiel **39.1** (leicht auffällig). Keine Tabellen, keine Codeblöcke.
"""


def ollama_base_url() -> str:
    return (os.getenv("OLLAMA_BASE_URL") or _DEFAULT_BASE).rstrip("/")


def llm_model() -> str:
    return os.getenv("LLM_MODEL") or os.getenv("OLLAMA_CHAT_MODEL") or "qwen2.5:latest"


def embed_model() -> str:
    return os.getenv("EMBEDDING_MODEL") or os.getenv("OLLAMA_EMBED_MODEL") or "qwen3-embedding:4b"


def _normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(self, base_url: str | None = None, *, timeout: float = 180.0) -> None:
        self.base_url = (base_url or ollama_base_url()).rstrip("/")
        self.timeout = timeout

    def _post(self, path: str, payload: dict[str, Any]) -> httpx.Response:
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(f"{self.base_url}{path}", json=payload)
        except httpx.HTTPError as exc:
            raise OllamaError(f"Ollama nicht erreichbar ({self.base_url}): {exc}") from exc
        if response.status_code >= 400:
            raise OllamaError(f"{path} HTTP {response.status_code}: {response.text[:300]}")
        return response

    def embed(
        self,
        texts: list[str],
        *,
        model: str | None = None,
        dimensions: int | None = None,
    ) -> list[list[float]]:
        if not texts:
            return []
        payload: dict[str, Any] = {
            "model": model or embed_model(),
            "input": texts if len(texts) > 1 else texts[0],
        }
        if dimensions:
            payload["dimensions"] = dimensions
        r = self._post("/api/embed", payload)
        data = r.json()
        vectors = data.get("embeddings")
        if not isinstance(vectors, list) or not vectors:
            # ältere /api/embeddings-Antwort
            emb = data.get("embedding")
            if isinstance(emb, list):
                vectors = [emb]
            else:
                raise OllamaError(f"Unerwartete Embed-Antwort: {data!r}"[:400])
        return [_normalize([float(x) for x in v]) for v in vectors]

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        temperature: float = 0.2,
    ) -> str:
        payload = {
            "model": model or llm_model(),
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature},
        }
        r = self._post("/api/chat", payload)
        data = r.json()
        msg = data.get("message") or {}
        content = msg.get("content")
        if not content:
            raise OllamaError(f"Leere Chat-Antwort: {data!r}"[:400])
        return str(content).strip()


class OllamaEmbedder:
    def __init__(
        self,
        model_id: str | None = None,
        *,
        base_url: str | None = None,
        dim: int | None = None,
        client: OllamaClient | None = None,
    ) -> None:
        self.model_id = model_id or embed_model()
        self._client = client or OllamaClient(base_url)
        self._dim_hint = dim
        self._dim: int | None = dim

    @property
    def dim(self) -> int:
        if self._dim is None:
            probe = self.embed_query("dimension probe")
            self._dim = len(probe)
        return self._dim

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        # Batches halten Timeouts und Kontext klein
        out: list[list[float]] = []
        batch_size = 16
        for i in range(0, len(texts), batch_size):
            chunk = texts[i : i + batch_size]
            out.extend(self._client.embed(chunk, model=self.model_id, dimensions=self._dim_hint))
        if out and self._dim is None:
            self._dim = len(out[0])
        return out

    def embed_query(self, text: str) -> list[float]:
        instructed = _QUERY_INSTRUCT.format(query=text)
        vecs = self._client.embed([instructed], model=self.model_id, dimensions=self._dim_hint)
        if self._dim is None and vecs:
            self._dim = len(vecs[0])
        return vecs[0]


def build_rag_messages(
    question: str,
    context_blocks: list[str],
    *,
    patient_refs: list[str] | None = None,
) -> list[dict[str, str]]:
    focus = ""
    if patient_refs:
        names = ", ".join(patient_refs)
        focus = (
            f"Die Frage meint ausschließlich Patient {names}. "
            "Nenne keine andere Patientennummer.\n\n"
        )
    if context_blocks:
        ctx = "\n\n---\n\n".join(context_blocks)
        user = (
            f"{focus}Frage des Fachpersonals:\n{question}\n\n"
            f"Kontext aus der PROM-Vector-DB:\n{ctx}\n\n"
            "Antworte gestützt auf diesen Kontext."
        )
    else:
        user = (
            f"{focus}Frage des Fachpersonals:\n{question}\n\n"
            "Es liegen keine RAG-Treffer vor. Erkläre kurz, dass kein passender "
            "PROM-Kontext gefunden wurde, und was als Nächstes sinnvoll wäre "
            "(z. B. CSV-Ingest oder präzisere Frage)."
        )
    return [
        {"role": "system", "content": ASSIST_SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]
