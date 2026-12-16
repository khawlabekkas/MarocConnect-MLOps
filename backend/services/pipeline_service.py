"""Suivi et déclenchement du pipeline Prefect de M1/M2.

- l'état courant vient de src.pipelines.status (fichier écrit par le flow) ;
- l'historique des flow runs vient de l'API Prefect (polling) si PREFECT_API_URL est définie ;
- le déclenchement appelle marocconnect_pipeline() dans un thread : M3 ne duplique pas le pipeline.
"""
from __future__ import annotations

import threading
from datetime import datetime, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import PREFECT_API_URL
from backend.database import Alert, PipelineRun, SessionLocal

# Étapes du flow marocconnect_pipeline (src/pipelines/forecast_flow.py), dans l'ordre.
PIPELINE_STEPS = [
    ("source", "Vérification de la source"),
    ("validation", "Validation des données (M1)"),
    ("dvc", "Versionnement DVC (M1)"),
    ("changes", "Détection des changements"),
    ("training", "Entraînement et évaluation (M2)"),
    ("registry", "Enregistrement MLflow (M2)"),
    ("promotion", "Décision de promotion (M2)"),
    ("serving", "Modèle servi par l'API (M3)"),
]

_lock = threading.Lock()


class PipelineUnavailable(RuntimeError):
    pass


class PipelineBusy(RuntimeError):
    pass


def get_status() -> dict:
    from src.pipelines.status import get_pipeline_status

    status = get_pipeline_status()
    status["steps"] = _steps(status)
    return status


def _steps(status: dict) -> list[dict]:
    state = status.get("status", "NOT_EXECUTED")
    stage = status.get("stage")
    decision = status.get("decision")
    keys = [k for k, _ in PIPELINE_STEPS]
    if state == "COMPLETED":
        skipped = decision == "SKIP_RETRAINING"
        return [
            {
                "key": k,
                "label": label,
                "state": "skipped" if skipped and k in ("training", "registry", "promotion") else "done",
            }
            for k, label in PIPELINE_STEPS
        ]
    if state in ("RUNNING", "FAILED"):
        current = "training" if stage == "training" else "source"
        idx = keys.index(current)
        return [
            {
                "key": k,
                "label": label,
                "state": "done" if i < idx else ("failed" if state == "FAILED" else "running") if i == idx else "pending",
            }
            for i, (k, label) in enumerate(PIPELINE_STEPS)
        ]
    return [{"key": k, "label": label, "state": "pending"} for k, label in PIPELINE_STEPS]


def prefect_flow_runs(limit: int = 10) -> dict:
    if not PREFECT_API_URL:
        return {"available": False, "detail": "PREFECT_API_URL non configurée", "runs": []}
    try:
        r = httpx.post(
            f"{PREFECT_API_URL}/flow_runs/filter",
            json={"limit": limit, "sort": "START_TIME_DESC"},
            timeout=5,
        )
        r.raise_for_status()
    except httpx.HTTPError as exc:
        return {"available": False, "detail": f"Prefect injoignable : {exc}", "runs": []}
    runs = [
        {
            "id": fr.get("id"),
            "name": fr.get("name"),
            "state": fr.get("state_type"),
            "state_name": fr.get("state_name"),
            "start_time": fr.get("start_time"),
            "end_time": fr.get("end_time"),
            "duration_s": fr.get("total_run_time"),
            "parameters": fr.get("parameters"),
        }
        for fr in r.json()
    ]
    return {"available": True, "detail": "ok", "runs": runs}


def list_runs(db: Session, limit: int = 20) -> list[PipelineRun]:
    return list(db.scalars(select(PipelineRun).order_by(PipelineRun.started_at.desc()).limit(limit)))


def trigger(db: Session, force_retrain: bool) -> PipelineRun:
    try:
        from src.pipelines.forecast_flow import marocconnect_pipeline
    except Exception as exc:  # noqa: BLE001 - Prefect ou dépendances M2 absents
        raise PipelineUnavailable(f"Pipeline Prefect indisponible dans ce déploiement : {exc}") from exc

    if not _lock.acquire(blocking=False):
        raise PipelineBusy("Une exécution du pipeline est déjà en cours.")
    try:
        run = PipelineRun(status="RUNNING", force_retrain=force_retrain)
        db.add(run)
        db.commit()
    except Exception:
        _lock.release()
        raise

    threading.Thread(
        target=_execute, args=(run.id, marocconnect_pipeline, force_retrain), daemon=True
    ).start()
    return run


def _execute(run_id: int, flow_fn, force_retrain: bool) -> None:
    db = SessionLocal()
    try:
        run = db.get(PipelineRun, run_id)
        try:
            result = flow_fn(force_retrain=force_retrain) or {}
            run.status = str(result.get("status", "COMPLETED")).upper()
            run.decision = result.get("decision")
            run.flow_run_id = result.get("pipeline_run_id")
        except Exception as exc:  # noqa: BLE001
            run.status = "FAILED"
            run.error = str(exc)[:2000]
            db.add(Alert(level="critical", kind="pipeline", message=f"Échec du pipeline : {exc}"))
        if run.flow_run_id is None:
            run.flow_run_id = get_status().get("pipeline_run_id")
        run.finished_at = datetime.now(timezone.utc)
        db.commit()

        # Le champion a pu changer : on resynchronise les versions servies.
        from backend.services.model_service import sync_registry

        sync_registry(db)
    finally:
        db.close()
        _lock.release()
