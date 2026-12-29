"""FastAPI application factory."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from interfaces.web.config import WEB_HOST, WEB_PORT
from interfaces.web.lifespan import lifespan
from interfaces.web.routers import (
    dashboard,
    prompts,
    versions,
    diff,
    risk,
    merge,
    tests,
    evaluations,
    webhooks,
    export,
    ws,
    ui_ops,
)

STATIC_DIR = Path(__file__).parent / "static"


class NoCacheStaticFiles(StaticFiles):
    """Static files for the dev UI; avoid stale JS/CSS during iteration."""

    async def get_response(self, path: str, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-store, max-age=0"
        return response


def create_app() -> FastAPI:
    app = FastAPI(title="Prompt Versioning Tool", version="0.1.0", lifespan=lifespan)

    @app.get("/", response_class=FileResponse)
    def serve_index():
        """Serve the dashboard SPA at root."""
        return FileResponse(
            STATIC_DIR / "index.html",
            media_type="text/html",
            headers={"Cache-Control": "no-store, max-age=0"},
        )

    app.include_router(dashboard.router, prefix="/api", tags=["dashboard"])
    app.include_router(prompts.router, prefix="/api/prompts", tags=["prompts"])
    app.include_router(versions.router, prefix="/api/versions", tags=["versions"])
    app.include_router(diff.router, prefix="/api/diff", tags=["diff"])
    app.include_router(risk.router, prefix="/api/risk", tags=["risk"])
    app.include_router(merge.router, prefix="/api/merge", tags=["merge"])
    app.include_router(tests.router, prefix="/api/tests", tags=["tests"])
    app.include_router(evaluations.router, prefix="/api/evaluations", tags=["evaluations"])
    app.include_router(webhooks.router, prefix="/api/webhooks", tags=["webhooks"])
    app.include_router(export.router, prefix="/api/export", tags=["export"])
    app.include_router(ws.router, prefix="/api/ws", tags=["ws"])
    app.include_router(ui_ops.router, prefix="/api/ui", tags=["ui"])
    if STATIC_DIR.exists():
        app.mount("/static", NoCacheStaticFiles(directory=str(STATIC_DIR)), name="static")
    return app
