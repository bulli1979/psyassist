from __future__ import annotations

import pytest
from fastapi.security import HTTPAuthorizationCredentials
from tests.auth_helpers import auth_headers as build_auth_headers

from prom_api.auth import decode_principal
from prom_api.config import Settings


def test_chat_stub(client, auth_headers):
    r = client.post("/chat", headers=auth_headers, json={"message": "Hallo Schmerz"})
    assert r.status_code == 200
    body = r.json()
    assert body["conversation_id"]
    assert "reply" in body


def test_settings_get_and_patch(client, auth_headers):
    g = client.get("/settings", headers=auth_headers)
    assert g.status_code == 200
    assert "storage" in g.json()
    assert g.json()["storage"]["data"]["strategy"] == "local"

    p = client.patch("/settings", headers=auth_headers, json={"llm_default_model": "llama"})
    assert p.status_code == 200
    assert p.json()["values"]["llm_default_model"] == "llama"


def test_settings_patch_forbidden_without_admin(client, auth_headers_user_only):
    r = client.patch(
        "/settings",
        headers=auth_headers_user_only,
        json={"llm_default_model": "x"},
    )
    assert r.status_code == 403


def test_unauthenticated_rejected(client):
    r = client.get("/settings")
    assert r.status_code == 401


@pytest.mark.security
def test_msal_mode_requires_token(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "msal")
    s = Settings(
        raw={
            "auth": {
                "mode": "msal",
                "tenant_id": "11111111-1111-1111-1111-111111111111",
                "audience": "api://prom-api",
            }
        }
    )
    with pytest.raises(Exception) as ei:
        decode_principal(None, s)
    assert ei.value.status_code == 401


@pytest.mark.security
def test_insecure_mode_decodes_without_signature(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "insecure")
    import jwt

    token = jwt.encode(
        {"sub": "lab", "roles": ["PromChat.User"]},
        key="x",
        algorithm="HS256",
    )
    s = Settings(raw={"auth": {"mode": "insecure"}})
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    p = decode_principal(creds, s)
    assert p.sub == "lab"
    assert "PromChat.User" in p.roles


def test_auth_headers_for_fachpersonal():
    h = build_auth_headers(roles=["PromChat.User"])
    assert h["Authorization"].startswith("Bearer ")
