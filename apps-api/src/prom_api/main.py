from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from prom_api import __version__
from prom_api.config import get_settings
from prom_api.deps import get_storage, reset_caches
from prom_api.routes import admin, chat, graph, health, ingest, survey
from prom_api.routes import settings as settings_routes


@asynccontextmanager
async def lifespan(_: FastAPI):
    reset_caches()
    get_settings()
    get_storage()
    yield


def create_app() -> FastAPI:
    cfg = get_settings()
    app = FastAPI(
        title="PROM Grounded AI API",
        version=__version__,
        lifespan=lifespan,
    )
    # Klinik/Intranet: nur explizite Origins (Azure App Registration / Config).
    # Kein Fallback auf "*" — sonst Credentials-Risiko bei leerer Config.
    origins = [o for o in cfg.cors_origins if o and o != "*"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=bool(origins),
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept"],
    )
    app.include_router(health.router)
    app.include_router(graph.router)
    app.include_router(survey.router)
    app.include_router(admin.router)
    app.include_router(chat.router)
    app.include_router(settings_routes.router)
    app.include_router(ingest.router)
    return app


app = create_app()
