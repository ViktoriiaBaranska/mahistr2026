"""FoodEstimation API.

Run (from the project root):
    docker compose up -d db
    .venv/Scripts/python -m alembic -c backend/alembic.ini upgrade head
    .venv/Scripts/python -m uvicorn app.main:app --app-dir backend --reload
Docs: http://localhost:8000/docs   (OpenAPI JSON: /openapi.json — importable into Postman)
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool

from .api.v1 import analysis, auth, food_classes, meals, profile
from .core.config import get_settings
from .db.session import SessionLocal
from .services import ml
from .services.food_classes import seed_food_classes

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("foodest")


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    if s.environment != "test":
        try:
            with SessionLocal() as db:
                seed_food_classes(db)
        except Exception:
            log.exception("could not seed food classes (did you run `alembic upgrade head`?)")
        if s.ml_enabled and s.ml_preload:
            await run_in_threadpool(ml.get_pipeline)
    yield


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title=s.app_name, version="0.1.0", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_origins, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])
    v1 = APIRouter(prefix="/api/v1")
    for r in (auth.router, profile.router, food_classes.router, analysis.router, meals.router):
        v1.include_router(r)

    @v1.get("/health", tags=["system"])
    def health():
        return {"status": "ok", "ml_enabled": s.ml_enabled, "ml_loaded": ml.is_loaded()}

    app.include_router(v1)
    return app


app = create_app()
