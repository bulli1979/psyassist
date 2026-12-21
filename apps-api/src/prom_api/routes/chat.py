from __future__ import annotations

import os
from uuid import uuid4

from fastapi import APIRouter, Depends

from prom_api.auth import Principal, require_roles
from prom_api.chat_focus import (
    build_citations,
    context_blocks,
    resolve_named_patients,
    with_patient_summaries,
)
from prom_api.config import Settings, get_settings
from prom_api.deps import get_storage
from prom_api.embeddings import get_embedder
from prom_api.models import ChatRequest, ChatResponse, utcnow
from prom_api.ollama_client import OllamaClient, OllamaError, build_rag_messages, llm_model
from prom_api.storage import StorageBundle

router = APIRouter(tags=["chat"])


def _llm_enabled() -> bool:
    provider = (os.getenv("LLM_PROVIDER") or "ollama").lower()
    return provider not in {"none", "off", "stub", "hash"}


@router.post("/chat", response_model=ChatResponse)
def chat(
    body: ChatRequest,
    _: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
    settings: Settings = Depends(get_settings),
):
    cid = body.conversation_id or str(uuid4())
    conv = storage.data.get_conversation(cid) or {
        "id": cid,
        "messages": [],
        "created_at": utcnow().isoformat(),
    }
    conv["messages"].append({"role": "user", "content": body.message, "at": utcnow().isoformat()})

    top_k = int(settings.rag.get("top_k") or 6)
    embedder = get_embedder()
    try:
        query_vec = embedder.embed_query(body.message)
    except OllamaError as exc:
        reply = (
            f"Die Suche konnte nicht starten, weil Ollama nicht erreichbar ist: {exc}. "
            "Ollama auf dem Host starten und die Frage erneut senden."
        )
        conv["messages"].append({"role": "assistant", "content": reply, "at": utcnow().isoformat()})
        storage.data.upsert_conversation(conv)
        return ChatResponse(conversation_id=cid, reply=reply, citations=[])
    named = resolve_named_patients(storage, body.message)
    patient_ids = {patient.id for patient in named} or None
    hits = storage.vector.search(query_vec, top_k=top_k, patient_ids=patient_ids)
    hits = with_patient_summaries(storage, named, hits)
    # Zusammenfassung + Treffer: genug Platz für den Überblick
    context_limit = top_k + len(named)
    citations = build_citations(storage, hits)
    snippets = context_blocks(storage, hits, limit=context_limit)
    refs = [patient.external_ref or patient.id for patient in named]

    if _llm_enabled():
        try:
            client = OllamaClient()
            reply = client.chat(build_rag_messages(body.message, snippets, patient_refs=refs))
        except OllamaError as e:
            reply = (
                f"Ollama-Chat fehlgeschlagen ({llm_model()}): {e}\n\n"
                "Fallback — gefundene PROM-Ausschnitte:\n"
                + ("\n".join(f"- {s[:240]}" for s in snippets) if snippets else "(keine Treffer)")
            )
    elif snippets:
        reply = (
            f"Basierend auf PROM-Kontext (Embedding: {embedder.model_id}, LLM aus):\n\n"
            + "\n".join(f"- {s[:240]}" for s in snippets)
        )
    else:
        reply = (
            "Kein RAG-Treffer im Vector-Store. "
            "CSV hochladen / Ingest ausführen oder Frage umformulieren."
        )

    conv["messages"].append({"role": "assistant", "content": reply, "at": utcnow().isoformat()})
    storage.data.upsert_conversation(conv)
    return ChatResponse(conversation_id=cid, reply=reply, citations=citations)
