from fastapi import APIRouter, Depends

from prom_api.deps import get_storage
from prom_api.storage import StorageBundle

router = APIRouter(tags=["health"])


@router.get("/health")
def health(storage: StorageBundle = Depends(get_storage)):
    return {"status": "ok", "storage": storage.meta}
