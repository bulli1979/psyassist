from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends

from prom_api.auth import Principal, require_roles
from prom_api.config import Settings, get_settings
from prom_api.deps import get_storage
from prom_api.embeddings import reset_embedder
from prom_api.ingest.runner import (
    default_ingest_settings,
    merge_ingest_settings,
    redact_ingest_settings,
)
from prom_api.storage import StorageBundle

router = APIRouter(prefix="/settings", tags=["settings"])


def _is_admin(principal: Principal) -> bool:
    return "PromChat.Admin" in principal.roles


def _public_settings_body(
    *,
    principal: Principal,
    storage: StorageBundle,
    settings: Settings,
) -> dict[str, Any]:
    stored = storage.data.get_app_settings()
    defaults = settings.raw.get("app_settings", {})
    merged = {**defaults, **{k: v for k, v in stored.items() if k != "ingest"}}
    ingest = merge_ingest_settings(stored.get("ingest"))
    body: dict[str, Any] = {
        "values": merged,
        "auth_mode": settings.auth_mode,
        "rag": {"write_mode": settings.rag.get("write_mode", "ingest_only")},
    }
    if _is_admin(principal):
        body["storage"] = settings.storage
        body["storage_active"] = storage.meta
        body["survey"] = settings.survey
        body["rag"] = settings.rag
        body["ingest"] = redact_ingest_settings(ingest)
        body["ingest_defaults"] = redact_ingest_settings(default_ingest_settings())
    return body


@router.get("")
def get_settings_view(
    principal: Principal = Depends(require_roles("PromChat.User", "PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
    settings: Settings = Depends(get_settings),
):
    return _public_settings_body(principal=principal, storage=storage, settings=settings)


@router.patch("")
def patch_settings(
    body: dict[str, Any] = Body(default_factory=dict),
    principal: Principal = Depends(require_roles("PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
    settings: Settings = Depends(get_settings),
):
    values = body.get("values") if isinstance(body.get("values"), dict) else None
    ingest_patch = body.get("ingest")
    # Rückwärtskompatibel: flaches JSON ohne values/ingest
    if values is None and ingest_patch is None:
        values = {k: v for k, v in body.items() if k not in {"storage", "ingest"}}
        ingest_patch = body.get("ingest")

    current = storage.data.get_app_settings()
    if values:
        values = dict(values)
        values.pop("storage", None)
        current.update(values)

    if isinstance(ingest_patch, dict):
        merged = merge_ingest_settings(current.get("ingest"))
        if "embedding" in ingest_patch and isinstance(ingest_patch["embedding"], dict):
            merged["embedding"] = {**merged["embedding"], **ingest_patch["embedding"]}
        if "sources" in ingest_patch and isinstance(ingest_patch["sources"], dict):
            for key, val in ingest_patch["sources"].items():
                if key == "limesurvey":
                    continue  # entfernt; Primärquelle = Survey-App (local_db)
                if not isinstance(val, dict):
                    continue
                prev = dict(merged["sources"].get(key) or {})
                merged["sources"][key] = {**prev, **val}
            merged["sources"].pop("limesurvey", None)
        # Embedding-Modell fest auf Best-Choice defaulten wenn leer
        emb = merged["embedding"]
        emb.setdefault("provider", "sentence_transformers")
        emb.setdefault("model", "Qwen/Qwen3-Embedding-4B")
        current["ingest"] = merged
        reset_embedder()

    storage.data.set_app_settings(current)
    return _public_settings_body(principal=principal, storage=storage, settings=settings)
