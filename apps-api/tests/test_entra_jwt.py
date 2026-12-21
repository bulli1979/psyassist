from __future__ import annotations

import time
from unittest.mock import MagicMock

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.security import HTTPAuthorizationCredentials

from prom_api.auth import decode_principal
from prom_api.config import Settings
from prom_api.entra import (
    EntraAuthConfig,
    EntraJwtValidator,
    entra_config_from_settings,
    extract_roles,
    reset_entra_validators,
)


@pytest.fixture()
def rsa_keypair():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_pem = key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return key, private_pem, public_pem


def _msal_settings(tenant: str = "11111111-1111-1111-1111-111111111111") -> Settings:
    return Settings(
        raw={
            "auth": {
                "mode": "msal",
                "tenant_id": tenant,
                "audience": "api://prom-api",
                "issuer": f"https://login.microsoftonline.com/{tenant}/v2.0",
            }
        }
    )


def _sign_token(private_key, *, tenant: str, aud: str = "api://prom-api", **extra) -> str:
    now = int(time.time())
    payload = {
        "sub": "user-1",
        "oid": "user-1",
        "tid": tenant,
        "aud": aud,
        "iss": f"https://login.microsoftonline.com/{tenant}/v2.0",
        "iat": now,
        "nbf": now,
        "exp": now + 3600,
        "roles": ["PromChat.User", "PromPatient.User"],
        **extra,
    }
    return jwt.encode(payload, private_key, algorithm="RS256", headers={"kid": "test-kid"})


def test_extract_roles_from_roles_and_scp():
    assert extract_roles({"roles": ["PromChat.Admin"], "scp": "PromChat.User openid"}) == [
        "PromChat.Admin",
        "PromChat.User",
        "openid",
    ]


def test_entra_config_requires_tenant(monkeypatch):
    monkeypatch.delenv("ENTRA_TENANT_ID", raising=False)
    with pytest.raises(ValueError, match="tenant_id"):
        entra_config_from_settings({"audience": "api://prom-api"})


def test_msal_rejects_missing_token(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "msal")
    s = _msal_settings()
    with pytest.raises(Exception) as ei:
        decode_principal(None, s)
    assert ei.value.status_code == 401


@pytest.mark.security
def test_msal_rejects_dev_token_backdoor(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "msal")
    s = _msal_settings()
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials="dev-token")
    with pytest.raises(Exception) as ei:
        decode_principal(creds, s)
    assert ei.value.status_code in (401, 500)


@pytest.mark.security
def test_msal_rejects_forged_hs256(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "msal")
    tenant = "11111111-1111-1111-1111-111111111111"
    monkeypatch.setenv("ENTRA_TENANT_ID", tenant)
    reset_entra_validators()
    s = _msal_settings(tenant)
    token = jwt.encode(
        {
            "sub": "attacker",
            "roles": ["PromChat.Admin"],
            "aud": "api://prom-api",
            "iss": f"https://login.microsoftonline.com/{tenant}/v2.0",
            "exp": int(time.time()) + 3600,
            "iat": int(time.time()),
            "tid": tenant,
        },
        key="not-microsoft",
        algorithm="HS256",
    )

    mock_client = MagicMock()
    mock_client.get_signing_key_from_jwt.side_effect = jwt.PyJWKClientError("no matching key")
    cfg = EntraAuthConfig(tenant_id=tenant, audience="api://prom-api")
    validator = EntraJwtValidator(cfg, jwks_client=mock_client)
    monkeypatch.setattr("prom_api.auth.get_entra_validator", lambda _auth: validator)

    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    with pytest.raises(Exception) as ei:
        decode_principal(creds, s)
    assert ei.value.status_code == 401


@pytest.mark.security
def test_msal_accepts_valid_rs256_via_mocked_jwks(monkeypatch, rsa_keypair):
    monkeypatch.setenv("AUTH_MODE", "msal")
    tenant = "11111111-1111-1111-1111-111111111111"
    monkeypatch.setenv("ENTRA_TENANT_ID", tenant)
    reset_entra_validators()

    private_key, _, _ = rsa_keypair
    token = _sign_token(private_key, tenant=tenant)

    mock_client = MagicMock()
    mock_signing = MagicMock()
    mock_signing.key = private_key.public_key()
    mock_client.get_signing_key_from_jwt.return_value = mock_signing

    cfg = EntraAuthConfig(tenant_id=tenant, audience="api://prom-api")
    validator = EntraJwtValidator(cfg, jwks_client=mock_client)

    def fake_get_validator(auth):
        return validator

    monkeypatch.setattr("prom_api.auth.get_entra_validator", fake_get_validator)

    s = _msal_settings(tenant)
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    principal = decode_principal(creds, s)
    assert principal.sub == "user-1"
    assert "PromChat.User" in principal.roles
    mock_client.get_signing_key_from_jwt.assert_called_once()


@pytest.mark.security
def test_msal_rejects_wrong_audience(monkeypatch, rsa_keypair):
    monkeypatch.setenv("AUTH_MODE", "msal")
    tenant = "11111111-1111-1111-1111-111111111111"
    private_key, _, _ = rsa_keypair
    token = _sign_token(private_key, tenant=tenant, aud="api://wrong-api")

    mock_client = MagicMock()
    mock_signing = MagicMock()
    mock_signing.key = private_key.public_key()
    mock_client.get_signing_key_from_jwt.return_value = mock_signing

    cfg = EntraAuthConfig(tenant_id=tenant, audience="api://prom-api")
    validator = EntraJwtValidator(cfg, jwks_client=mock_client)
    with pytest.raises(jwt.InvalidAudienceError):
        validator.validate(token)


@pytest.mark.security
def test_msal_rejects_wrong_issuer(monkeypatch, rsa_keypair):
    tenant = "11111111-1111-1111-1111-111111111111"
    private_key, _, _ = rsa_keypair
    token = _sign_token(
        private_key,
        tenant=tenant,
        iss="https://evil.example/v2.0",
    )

    mock_client = MagicMock()
    mock_signing = MagicMock()
    mock_signing.key = private_key.public_key()
    mock_client.get_signing_key_from_jwt.return_value = mock_signing

    cfg = EntraAuthConfig(tenant_id=tenant, audience="api://prom-api")
    validator = EntraJwtValidator(cfg, jwks_client=mock_client)
    with pytest.raises(jwt.InvalidIssuerError):
        validator.validate(token)
