from __future__ import annotations

from prom_api.config import load_settings


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["storage"]["data"] == "local"


def test_load_settings_merges_file(tmp_path, monkeypatch):
    cfg = tmp_path / "c.yaml"
    cfg.write_text("survey:\n  public_base_url: https://survey.test\n", encoding="utf-8")
    monkeypatch.delenv("SURVEY_PUBLIC_BASE_URL", raising=False)
    s = load_settings(str(cfg))
    assert s.survey["public_base_url"] == "https://survey.test"
    assert s.survey_deeplink("abc") == "https://survey.test/s/abc"
