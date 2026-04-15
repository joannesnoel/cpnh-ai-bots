"""FastAPI application factory."""

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from cpnh_assistant.api.auth import router as auth_router
from cpnh_assistant.api.documents import router as documents_router


def create_app() -> FastAPI:
    app = FastAPI(
        title="Cornell-CPNH AI Research Assistant",
        version="0.1.0",
    )

    cors_origins = os.environ.get(
        "CORS_ORIGINS",
        "http://localhost:5173,http://localhost:3000",
    ).split(",")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth_router)
    app.include_router(documents_router)

    @app.get("/api/health")
    async def health():
        return {"status": "ok"}

    # Serve React static build if it exists
    frontend_build = Path(__file__).resolve().parent.parent.parent.parent / "frontend" / "dist"
    if frontend_build.is_dir():
        app.mount("/", StaticFiles(directory=str(frontend_build), html=True), name="frontend")

    return app
