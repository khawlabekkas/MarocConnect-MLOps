"""Routes données (fonctions du Membre 1)."""
import json

from fastapi import APIRouter, File, HTTPException, Query, UploadFile

from backend.schemas import HistoryResponse, KpiResponse, UploadResponse
from backend.services import data_service

router = APIRouter(prefix="/data", tags=["Données (M1)"])


@router.get("/kpis", response_model=KpiResponse, summary="KPI de la dernière période")
def kpis():
    try:
        return data_service.get_kpis()
    except data_service.DataUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc


@router.get("/history", response_model=HistoryResponse, summary="Série historique du parc total Q")
def history():
    try:
        return data_service.get_history()
    except data_service.DataUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc


@router.get("/market", summary="Indicateurs de marché trimestriels : croissance, parts, HHI (M1)")
def market():
    try:
        return data_service.get_market()
    except data_service.DataUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc


@router.get("/validation", summary="Rapport de validation du dataset (13 contrôles M1)")
def validation():
    try:
        return data_service.get_validation_report()
    except data_service.DataUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc


@router.post(
    "/upload",
    response_model=UploadResponse,
    summary="Importer un fichier ANRT (validation M1, rejet si incorrect)",
    responses={422: {"description": "Fichier rejeté"}},
)
async def upload(file: UploadFile = File(...), save: bool = Query(False, description="Remplacer data/raw si valide")):
    content = await file.read()
    try:
        return data_service.validate_upload(content, file.filename or "", save=save)
    except ValueError as exc:
        msg = str(exc)
        try:
            detail = json.loads(msg)
        except json.JSONDecodeError:
            detail = msg
        raise HTTPException(422, detail) from exc
