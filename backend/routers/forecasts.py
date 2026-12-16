"""Routes prévisions (modèle approuvé du Membre 2)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import Prediction, get_db
from backend.schemas import ForecastResponse, PredictionRecord
from backend.services import model_service

router = APIRouter(prefix="/forecasts", tags=["Prévisions (M2)"])


@router.get("", response_model=ForecastResponse, summary="Prévoir le parc total Q sur 1 à 4 trimestres")
def forecast(horizon: int = Query(4, ge=1, le=4), db: Session = Depends(get_db)):
    try:
        return model_service.forecast(db, horizon)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except model_service.ServingError as exc:
        raise HTTPException(503, str(exc)) from exc


@router.get("/history", response_model=list[PredictionRecord], summary="Historique des prévisions servies")
def history(
    limit: int = Query(100, ge=1, le=1000),
    include_simulation: bool = False,
    db: Session = Depends(get_db),
):
    q = select(Prediction).order_by(Prediction.created_at.desc(), Prediction.horizon).limit(limit)
    if not include_simulation:
        q = q.where(Prediction.serving_source != "simulation")
    return list(db.scalars(q))
