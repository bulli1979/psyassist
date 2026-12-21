from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class Settings(BaseModel):
    raw: dict[str, Any] = Field(default_factory=dict)

    @property
    def storage(self) -> dict[str, Any]:
        return self.raw.get("storage", {})

    @property
    def auth(self) -> dict[str, Any]:
        return self.raw.get("auth", {})

    @property
    def survey(self) -> dict[str, Any]:
        return self.raw.get("survey", {})

    @property
    def graph(self) -> dict[str, Any]:
        return self.raw.get("graph", {})

    @property
    def rag(self) -> dict[str, Any]:
        return self.raw.get("rag", {})

    @property
    def cors_origins(self) -> list[str]:
        # Kein "*" als Default — Origins müssen in Config/Pipeline gesetzt werden
        raw = self.raw.get("cors", {}).get("allow_origins") or []
        return [str(o) for o in raw if o and str(o) != "*"]

    @property
    def auth_mode(self) -> str:
        # Default: Microsoft Entra (auch lokaler Dev-Tenant)
        return os.getenv("AUTH_MODE", self.auth.get("mode", "msal"))

    def survey_public_base(self) -> str:
        return str(self.survey.get("public_base_url", "http://localhost:3003")).rstrip("/")

    def survey_deeplink(self, uuid: str) -> str:
        base = self.survey_public_base()
        tmpl = self.survey.get("path_template", "/s/{uuid}")
        return f"{base}{tmpl.format(uuid=uuid)}"

    def survey_code_entry_url(self) -> str:
        """Übersicht, von der aus der Zugangscode eingegeben wird."""
        return f"{self.survey_public_base()}/"


def _default_config() -> dict[str, Any]:
    return {
        "storage": {
            "root": os.getenv("DATA_ROOT", "./data"),
            "data": {"strategy": "local", "local": {"path": "./data/db"}},
            "vector": {"strategy": "local", "local": {"path": "./data/vectors"}},
            "graph": {"strategy": "local", "local": {"path": "./data/graph"}},
            "documents": {"strategy": "local", "local": {"path": "./data/documents"}},
        },
        "auth": {
            # msal = Entra JWT+RBAC (Default, auch Dev-Tenant). insecure nur Lab/Tests.
            "mode": os.getenv("AUTH_MODE", "msal"),
            "tenant_id": os.getenv("ENTRA_TENANT_ID", ""),
            "audience": os.getenv("AUTH_AUDIENCE", "api://prom-api"),
            "issuer": "",  # default: https://login.microsoftonline.com/{tenant}/v2.0
            "jwks_uri": "",  # default: .../discovery/v2.0/keys
            "leeway_seconds": 60,
            "required_roles": {
                "chat": ["PromChat.User", "PromChat.Admin"],
                "settings_write": ["PromChat.Admin"],
                "patient": ["PromChat.User", "PromChat.Admin"],
            },
        },
        "survey": {
            "public_base_url": os.getenv("SURVEY_PUBLIC_BASE_URL", "http://localhost:3003"),
            "path_template": "/s/{uuid}",
            # Link nach Abschluss ungültig; TTL folgt später
            "after_complete": "invalidate",
        },
        "graph": {"similar": {"criteria": ["diagnosen", "alter", "geschlecht"], "limit": 10}},
        "rag": {
            "top_k": 6,
            "collection": "gi_ps_prom",
            # Nur systemischer Ingest (Survey-App / Upload) — kein User-Write
            "write_mode": "ingest_only",
        },
        "embedding": {
            "provider": "ollama",
            "model": "qwen3-embedding:4b",
        },
        "llm": {
            "provider": "ollama",
            "model": "qwen2.5:latest",
        },
        "ingest": {
            "embedding": {
                "provider": "ollama",
                "model": "qwen3-embedding:4b",
            },
            "sources": {
                "local_db": {"enabled": True},
                "local_files": {"enabled": False, "watch_dir": "./ingest-in"},
            },
        },
        "cors": {
            "allow_origins": [
                "http://localhost:3000",
                "http://localhost:3001",
                "http://localhost:3002",
                "http://localhost:3003",
            ]
        },
        "app_settings": {"llm_default_model": "gpt-4o", "rag_top_k": 6},
    }


def load_settings(path: str | None = None) -> Settings:
    cfg_path = path or os.getenv("CONFIG_PATH", "")
    data = _default_config()
    if cfg_path and Path(cfg_path).is_file():
        with open(cfg_path, encoding="utf-8") as f:
            loaded = yaml.safe_load(f) or {}
        data = _deep_merge(data, loaded)
    # Env overrides for survey base
    if os.getenv("SURVEY_PUBLIC_BASE_URL"):
        data.setdefault("survey", {})["public_base_url"] = os.environ["SURVEY_PUBLIC_BASE_URL"]
    if os.getenv("AUTH_MODE"):
        data.setdefault("auth", {})["mode"] = os.environ["AUTH_MODE"]
    if os.getenv("ENTRA_TENANT_ID"):
        data.setdefault("auth", {})["tenant_id"] = os.environ["ENTRA_TENANT_ID"]
    if os.getenv("AUTH_AUDIENCE"):
        data.setdefault("auth", {})["audience"] = os.environ["AUTH_AUDIENCE"]
    return Settings(raw=data)


def _deep_merge(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for k, v in overlay.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


@lru_cache
def get_settings() -> Settings:
    return load_settings()
