"""Routes monitoring : valeurs réelles, erreurs de prévision, alertes."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.schemas import ActualIn, ActualResult, AlertOut, MonitoringSummary
from backend.services import data_service, model_service, monitoring_service

router = APIRouter(prefix="/monitoring", tags=["Monitoring"])


@router.get("/summary", response_model=MonitoringSummary, summary="Erreurs, métriques et compteurs")
def summary(include_simulation: bool = True, db: Session = Depends(get_db)):
    return monitoring_service.summary(db, include_simulation)


@router.post("/actuals", response_model=ActualResult, summary="Déclarer une valeur réelle de Q")
def actual(body: ActualIn, db: Session = Depends(get_db)):
    created = monitoring_service.record_actual(db, body.period, body.value, source="manual")
    return {
        "period": body.period,
        "evaluated_predictions": len(created),
        "errors": [
            {
                "period": fe.period,
                "horizon": fe.horizon,
                "model": fe.model_family,
                "version": fe.model_version,
                "predicted": fe.predicted,
                "actual": fe.actual,
                "error": fe.error,
                "ape": fe.ape,
            }
            for fe in created
        ],
    }


@router.post("/actuals/sync", summary="Importer les valeurs réelles depuis le dataset M1")
def sync_actuals(db: Session = Depends(get_db)):
    try:
        hist = data_service.get_history()
    except data_service.DataUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    n = monitoring_service.sync_actuals(db, hist["points"], source=hist["source"])
    return {"source": hist["source"], "updated_periods": n}


@router.post("/simulate", summary="Rejouer le test final M2 (mode simulation, soutenance)")
def simulate(db: Session = Depends(get_db)):
    try:
        family = model_service.get_active_version(db).family
        return monitoring_service.simulate_replay(db, family)
    except (FileNotFoundError, ValueError, model_service.ServingError) as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/alerts", response_model=list[AlertOut], summary="Alertes (erreurs, pipeline, serving)")
def alerts(only_open: bool = False, limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    return monitoring_service.list_alerts(db, only_open, limit)


@router.post("/alerts/{alert_id}/resolve", response_model=AlertOut, summary="Marquer une alerte comme traitée")
def resolve(alert_id: int, db: Session = Depends(get_db)):
    alert = monitoring_service.resolve_alert(db, alert_id)
    if alert is None:
        raise HTTPException(404, "Alerte introuvable.")
    return alert
