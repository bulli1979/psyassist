from __future__ import annotations

from functools import lru_cache

from prom_api.config import get_settings
from prom_api.embeddings import reset_embedder
from prom_api.entra import reset_entra_validators
from prom_api.storage import StorageBundle, build_storage


@lru_cache
def get_storage() -> StorageBundle:
    settings = get_settings()
    return build_storage(settings.storage)


def reset_caches() -> None:
    get_settings.cache_clear()
    get_storage.cache_clear()
    reset_entra_validators()
    reset_embedder()
