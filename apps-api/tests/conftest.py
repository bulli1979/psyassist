from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from tests.auth_helpers import TENANT, install_mock_entra
from tests.auth_helpers import auth_headers as build_auth_headers

from prom_api.deps import reset_caches
from prom_api.main import create_app


@pytest.fixture()
def tmp_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    data = tmp_path / "data"
    data.mkdir()
    cfg = tmp_path / "api.yaml"
    cfg.write_text(
        f"""
storage:
  root: {data.as_posix()}
  data:
    strategy: local
    local:
      path: {(data / 'db').as_posix()}
  vector:
    strategy: local
    local:
      path: {(data / 'vectors').as_posix()}
  graph:
    strategy: local
    local:
      path: {(data / 'graph').as_posix()}
  documents:
    strategy: local
    local:
      path: {(data / 'documents').as_posix()}
auth:
  mode: msal
  tenant_id: "{TENANT}"
  audience: "api://prom-api"
survey:
  public_base_url: "http://localhost:3003"
  path_template: "/s/{{uuid}}"
  after_complete: invalidate
cors:
  allow_origins:
    - http://localhost:3002
    - http://localhost:3003
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("CONFIG_PATH", str(cfg))
    monkeypatch.setenv("DATA_ROOT", str(data))
    monkeypatch.setenv("EMBEDDING_PROVIDER", "hash")
    monkeypatch.setenv("EMBEDDING_DIM", "32")
    monkeypatch.setenv("LLM_PROVIDER", "none")
    install_mock_entra(monkeypatch)
    reset_caches()
    return data


@pytest.fixture()
def client(tmp_data: Path) -> TestClient:
    app = create_app()
    with TestClient(app) as c:
        yield c
    reset_caches()


@pytest.fixture()
def auth_headers() -> dict[str, str]:
    return build_auth_headers(roles=["PromChat.User", "PromChat.Admin", "PromPatient.User"])


@pytest.fixture()
def auth_headers_user_only() -> dict[str, str]:
    return build_auth_headers(roles=["PromChat.User"])
