"""Routes modèles : versions servables, comparaison, activation et retour arrière."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.schemas import ModelComparison, ModelVersionOut
from backend.services import model_service

router = APIRouter(prefix="/models", tags=["Modèles"])


@router.get("", response_model=list[ModelVersionOut], summary="Versions livrées par M2")
def versions(db: Session = Depends(get_db)):
    return model_service.list_versions(db)


@router.get("/active", response_model=ModelVersionOut, summary="Modèle actuellement servi")
def active(db: Session = Depends(get_db)):
    try:
        return model_service.get_active_version(db)
    except model_service.ServingError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/comparison", response_model=ModelComparison, summary="Comparaison validation / test (M2)")
def comparison():
    return model_service.model_comparison()


@router.get("/details", summary="Prévisions des 6 modèles, backtest et métriques par horizon (M2)")
def details():
    return model_service.model_details()


@router.get("/xai", summary="Explications SHAP / LIME et Model Card du champion (M2)")
def xai():
    return model_service.model_xai()


@router.post("/{version_id}/activate", response_model=ModelVersionOut, summary="Servir une version donnée")
def activate(version_id: int, db: Session = Depends(get_db)):
    try:
        return model_service.activate_version(db, version_id)
    except model_service.RollbackError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/rollback", response_model=ModelVersionOut, summary="Revenir à la version servie précédente")
def rollback(db: Session = Depends(get_db)):
    try:
        return model_service.rollback(db)
    except (model_service.RollbackError, model_service.ServingError) as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/sync", response_model=list[ModelVersionOut], summary="Resynchroniser avec les manifestes M2")
def sync(db: Session = Depends(get_db)):
    model_service.sync_registry(db)
    return model_service.list_versions(db)
