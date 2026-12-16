"""Routes pipeline MLOps (flow Prefect de M1/M2)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.schemas import PipelineRunOut, PipelineTrigger
from backend.services import pipeline_service

router = APIRouter(prefix="/pipeline", tags=["Pipeline MLOps"])


@router.get("/status", summary="État courant du pipeline et de ses étapes")
def status():
    return pipeline_service.get_status()


@router.get("/runs", response_model=list[PipelineRunOut], summary="Exécutions déclenchées depuis l'API")
def runs(limit: int = Query(20, ge=1, le=200), db: Session = Depends(get_db)):
    return pipeline_service.list_runs(db, limit)


@router.get("/prefect/runs", summary="Derniers flow runs lus sur l'API Prefect")
def prefect_runs(limit: int = Query(10, ge=1, le=50)):
    return pipeline_service.prefect_flow_runs(limit)


@router.post("/run", response_model=PipelineRunOut, status_code=202, summary="Lancer le pipeline Prefect")
def run(body: PipelineTrigger, db: Session = Depends(get_db)):
    try:
        return pipeline_service.trigger(db, body.force_retrain)
    except pipeline_service.PipelineBusy as exc:
        raise HTTPException(409, str(exc)) from exc
    except pipeline_service.PipelineUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
