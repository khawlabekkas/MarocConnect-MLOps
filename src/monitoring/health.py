"""Contrôles de santé des services (base, MLflow, Prefect, artefacts M1/M2)."""
from __future__ import annotations

import time
from pathlib import Path

import httpx
from sqlalchemy import text
from sqlalchemy.engine import Engine


def _timed(fn) -> dict:
    start = time.perf_counter()
    try:
        detail = fn()
        return {"status": "up", "detail": detail, "latency_ms": round((time.perf_counter() - start) * 1000, 1)}
    except Exception as exc:  # noqa: BLE001 - on veut remonter toute panne comme "down"
        return {"status": "down", "detail": str(exc)[:300], "latency_ms": None}


def check_database(engine: Engine) -> dict:
    def _ping():
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return engine.dialect.name

    return _timed(_ping)


def check_prefect(api_url: str) -> dict:
    if not api_url:
        return {"status": "disabled", "detail": "PREFECT_API_URL non configurée", "latency_ms": None}

    def _ping():
        r = httpx.get(f"{api_url}/health", timeout=3)
        r.raise_for_status()
        return "Prefect API joignable"

    return _timed(_ping)


def check_mlflow(tracking_uri: str) -> dict:
    if not tracking_uri:
        return {"status": "disabled", "detail": "MLFLOW_TRACKING_URI non configurée", "latency_ms": None}

    def _ping():
        import mlflow
        from mlflow.tracking import MlflowClient

        mlflow.set_tracking_uri(tracking_uri)
        n = len(MlflowClient().search_registered_models(max_results=50))
        return f"{n} modèle(s) enregistré(s)"

    return _timed(_ping)


def check_artifacts(paths: dict[str, Path]) -> dict:
    missing = [name for name, p in paths.items() if not p.exists()]
    if not missing:
        return {"status": "up", "detail": "tous les artefacts sont présents", "latency_ms": None}
    status = "degraded" if len(missing) < len(paths) else "down"
    return {"status": status, "detail": "manquants : " + ", ".join(missing), "latency_ms": None}
