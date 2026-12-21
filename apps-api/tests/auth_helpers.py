from __future__ import annotations

import time
from unittest.mock import MagicMock

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from prom_api.entra import EntraAuthConfig, EntraJwtValidator

TENANT = "11111111-1111-1111-1111-111111111111"
AUDIENCE = "api://prom-api"

_PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def make_access_token(
    *,
    roles: list[str] | None = None,
    sub: str = "test-user",
    tenant: str = TENANT,
    aud: str = AUDIENCE,
    extra: dict | None = None,
) -> str:
    now = int(time.time())
    payload = {
        "sub": sub,
        "oid": sub,
        "tid": tenant,
        "aud": aud,
        "iss": f"https://login.microsoftonline.com/{tenant}/v2.0",
        "iat": now,
        "nbf": now,
        "exp": now + 3600,
        "roles": roles or ["PromChat.User", "PromChat.Admin", "PromPatient.User"],
        **(extra or {}),
    }
    return jwt.encode(
        payload,
        _PRIVATE_KEY,
        algorithm="RS256",
        headers={"kid": "test-kid"},
    )


def install_mock_entra(monkeypatch, tenant: str = TENANT) -> EntraJwtValidator:
    mock_client = MagicMock()
    mock_signing = MagicMock()
    mock_signing.key = _PRIVATE_KEY.public_key()
    mock_client.get_signing_key_from_jwt.return_value = mock_signing
    cfg = EntraAuthConfig(tenant_id=tenant, audience=AUDIENCE)
    validator = EntraJwtValidator(cfg, jwks_client=mock_client)
    monkeypatch.setattr("prom_api.auth.get_entra_validator", lambda _auth: validator)
    monkeypatch.setenv("AUTH_MODE", "msal")
    monkeypatch.setenv("ENTRA_TENANT_ID", tenant)
    monkeypatch.setenv("AUTH_AUDIENCE", AUDIENCE)
    return validator


def auth_headers(roles: list[str] | None = None) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_access_token(roles=roles)}"}
