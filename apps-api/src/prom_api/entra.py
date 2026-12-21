from __future__ import annotations

import os
import threading
from dataclasses import dataclass
from typing import Any

import jwt
from jwt import PyJWKClient


@dataclass(frozen=True)
class EntraAuthConfig:
    tenant_id: str
    audience: str | list[str]
    issuer: str | None = None
    jwks_uri: str | None = None
    algorithms: tuple[str, ...] = ("RS256",)
    leeway_seconds: int = 60

    @property
    def resolved_issuer(self) -> str:
        if self.issuer:
            return self.issuer.rstrip("/")
        return f"https://login.microsoftonline.com/{self.tenant_id}/v2.0"

    @property
    def resolved_jwks_uri(self) -> str:
        if self.jwks_uri:
            return self.jwks_uri
        return f"https://login.microsoftonline.com/{self.tenant_id}/discovery/v2.0/keys"

    @property
    def accepted_issuers(self) -> set[str]:
        """v2.0 issuer + legacy sts.windows.net (v1 access tokens)."""
        tid = self.tenant_id
        primary = self.resolved_issuer
        return {
            primary,
            f"https://login.microsoftonline.com/{tid}/v2.0",
            f"https://sts.windows.net/{tid}/",
            f"https://login.microsoftonline.com/{tid}/",
        }


def entra_config_from_settings(auth: dict[str, Any]) -> EntraAuthConfig:
    tenant_id = (os.getenv("ENTRA_TENANT_ID") or auth.get("tenant_id") or "").strip()
    if not tenant_id or tenant_id.startswith("REPLACE_"):
        raise ValueError(
            "auth.tenant_id / ENTRA_TENANT_ID fehlt "
            "(Microsoft Entra Tenant-ID — lokal Dev-Tenant, in der Pipeline Prod)."
        )

    audience = os.getenv("AUTH_AUDIENCE") or auth.get("audience") or "api://prom-api"
    audiences: str | list[str]
    if isinstance(audience, list):
        audiences = [str(a) for a in audience]
    else:
        # Accept both api:// URI and optional Application (client) ID
        aud = str(audience)
        extra = auth.get("audience_aliases") or []
        audiences = [aud, *list(extra)] if extra else aud

    return EntraAuthConfig(
        tenant_id=tenant_id,
        audience=audiences,
        issuer=auth.get("issuer") or None,
        jwks_uri=auth.get("jwks_uri") or os.getenv("ENTRA_JWKS_URI") or None,
        leeway_seconds=int(auth.get("leeway_seconds") or 60),
    )


class EntraJwtValidator:
    """Validiert Bearer-Access-Tokens gegen Microsoft Entra JWKS (RS256)."""

    def __init__(self, cfg: EntraAuthConfig, *, jwks_client: PyJWKClient | None = None) -> None:
        self.cfg = cfg
        self._jwks = jwks_client or PyJWKClient(
            cfg.resolved_jwks_uri,
            cache_keys=True,
            lifespan=3600,
        )

    def validate(self, token: str) -> dict[str, Any]:
        try:
            signing_key = self._jwks.get_signing_key_from_jwt(token)
        except Exception as e:
            raise jwt.InvalidTokenError(f"JWKS/signing key: {e}") from e

        # First decode without issuer pin, then check against accepted set
        # (Entra may issue v1 or v2 iss depending on token version).
        try:
            payload = jwt.decode(
                token,
                signing_key.key,
                algorithms=list(self.cfg.algorithms),
                audience=self.cfg.audience,
                options={
                    "require": ["exp", "iat", "aud"],
                    "verify_iss": False,
                },
                leeway=self.cfg.leeway_seconds,
            )
        except jwt.PyJWTError:
            raise

        iss = str(payload.get("iss") or "").rstrip("/")
        accepted = {i.rstrip("/") for i in self.cfg.accepted_issuers}
        if iss not in accepted:
            raise jwt.InvalidIssuerError(
                f"Issuer {iss!r} nicht erlaubt für Tenant {self.cfg.tenant_id}"
            )

        tid = payload.get("tid")
        if tid and str(tid) != self.cfg.tenant_id:
            raise jwt.InvalidTokenError(f"Token-Tenant {tid!r} weicht von konfiguriertem Tenant ab")

        return payload


_validator_cache: dict[str, EntraJwtValidator] = {}
_validator_lock = threading.Lock()


def get_entra_validator(auth: dict[str, Any]) -> EntraJwtValidator:
    cfg = entra_config_from_settings(auth)
    key = f"{cfg.tenant_id}|{cfg.resolved_jwks_uri}|{cfg.audience}"
    with _validator_lock:
        existing = _validator_cache.get(key)
        if existing:
            return existing
        validator = EntraJwtValidator(cfg)
        _validator_cache[key] = validator
        return validator


def reset_entra_validators() -> None:
    with _validator_lock:
        _validator_cache.clear()


def extract_roles(payload: dict[str, Any]) -> list[str]:
    roles = payload.get("roles") or []
    if isinstance(roles, str):
        roles = [roles]
    # scp is space-separated scopes for delegated tokens
    scp = payload.get("scp") or payload.get("scope")
    if isinstance(scp, str) and scp.strip():
        roles = list(roles) + scp.split()
    return [str(r) for r in roles]
