"""FastAPI entrypoint for Green Vision AI."""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import get_cors_origins
from app.routers.predict import router as predict_router
from app.routers.auth import router as auth_router
from app.routers.workspace import router as workspace_router
from app.services.detector import DetectorService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def create_app(detector: DetectorService | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        service = detector or DetectorService()
        service.load_all()
        app.state.detector = service
        yield

    app = FastAPI(
        title="Green Vision AI API",
        description="Illumination-robust agricultural pest detection powered by YOLO11",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_cors_origins(),
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(predict_router)
    app.include_router(predict_router, prefix="/api")
    app.include_router(auth_router)
    app.include_router(auth_router, prefix="/api")
    app.include_router(workspace_router)
    app.include_router(workspace_router, prefix="/api")
    frontend_dist = Path(
        os.getenv(
            "FRONTEND_DIST_DIR",
            str(Path(__file__).resolve().parents[2] / "frontend" / "dist"),
        )
    )
    if frontend_dist.is_dir():
        app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
    return app


app = create_app()
