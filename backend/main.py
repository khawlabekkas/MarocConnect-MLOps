"""API MarocConnect (Membre 3) — point d'entrée FastAPI.

Lancement local, depuis la racine du projet :
    uvicorn backend.main:app --reload
Documentation Swagger : http://localhost:8000/docs
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.config import API_VERSION, CORS_ORIGINS
from backend.database import SessionLocal, run_migrations
from backend.routers import data, forecasts, health, models, monitoring, pipeline
from backend.services import data_service, model_service, monitoring_service

log = logging.getLogger("marocconnect.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    run_migrations()
    with SessionLocal() as db:
        model_service.sync_registry(db)
        try:
            hist = data_service.get_history()
            monitoring_service.sync_actuals(db, hist["points"], source=hist["source"])
        except data_service.DataUnavailable as exc:
            log.warning("Valeurs réelles non importées : %s", exc)
    yield


app = FastAPI(
    title="MarocConnect API",
    version=API_VERSION,
    description=(
        "Prévision du parc Internet au Maroc (données ANRT). "
        "Expose les données (M1), le modèle approuvé (M2), le pipeline Prefect et le monitoring (M3)."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("Erreur non gérée sur %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Erreur interne du serveur."})


for r in (health.router, data.router, forecasts.router, models.router, pipeline.router, monitoring.router):
    app.include_router(r, prefix="/api")


@app.get("/", include_in_schema=False)
def root():
    return {"name": "MarocConnect API", "version": API_VERSION, "docs": "/docs"}
