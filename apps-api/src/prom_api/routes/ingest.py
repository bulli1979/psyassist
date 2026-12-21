from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, File, HTTPException, UploadFile

from prom_api.auth import Principal, require_roles
from prom_api.deps import get_storage
from prom_api.embeddings import reset_embedder
from prom_api.ingest.runner import ingest_uploaded_file, merge_ingest_settings, run_ingest
from prom_api.storage import StorageBundle

router = APIRouter(prefix="/ingest", tags=["ingest"])

_MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MiB


@router.post("/run")
def ingest_run(
    body: dict[str, Any] = Body(default_factory=dict),
    _: Principal = Depends(require_roles("PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    """Admin: Quellen in die Vector-DB einlesen.

    body.sources: ["local_db","local_files"] — Default: local_db (Survey-App)
    """
    sources = body.get("sources")
    if sources is not None and not isinstance(sources, list):
        sources = None
    stored = storage.data.get_app_settings()
    ingest_cfg = merge_ingest_settings(stored.get("ingest"))
    reset_embedder()
    return run_ingest(storage, sources=sources, ingest_cfg=ingest_cfg)


@router.post("/upload")
async def ingest_upload(
    file: UploadFile = File(...),
    _: Principal = Depends(require_roles("PromChat.Admin")),
    storage: StorageBundle = Depends(get_storage),
):
    """Admin: eine CSV- oder JSON-Datei hochladen und sofort indexieren."""
    filename = file.filename or "upload.csv"
    suffix = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""
    if suffix not in {".csv", ".json"}:
        raise HTTPException(status_code=400, detail="Nur .csv oder .json erlaubt")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Leere Datei")
    if len(content) > _MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Datei zu groß (max. 25 MB)")

    stored = storage.data.get_app_settings()
    ingest_cfg = merge_ingest_settings(stored.get("ingest"))
    reset_embedder()
    try:
        return ingest_uploaded_file(
            storage,
            filename=filename,
            content=content,
            ingest_cfg=ingest_cfg,
        )
    except Exception as e:  # noqa: BLE001 — Fehlermeldung an Admin zurück
        raise HTTPException(status_code=400, detail=f"Import fehlgeschlagen: {e}") from e
