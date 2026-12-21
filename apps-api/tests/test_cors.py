from __future__ import annotations

from prom_api.config import Settings
from prom_api.main import create_app


def test_cors_origins_reject_wildcard():
    s = Settings(raw={"cors": {"allow_origins": ["*", "http://localhost:3000"]}})
    assert s.cors_origins == ["http://localhost:3000"]


def test_cors_empty_means_no_wildcard_fallback(tmp_data, monkeypatch):
    # App startet; Middleware ohne "*"-Fallback
    app = create_app()
    cors = [m for m in app.user_middleware if "CORSMiddleware" in str(m.cls)]
    assert cors
    # Origins kommen aus Fixture-Config (localhost), nie "*"
    from prom_api.config import get_settings

    origins = get_settings().cors_origins
    assert "*" not in origins
    assert all(o.startswith("http") for o in origins)
