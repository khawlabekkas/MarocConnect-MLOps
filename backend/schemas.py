"""Contrats REST de l'API MarocConnect (Pydantic)."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Source = Literal["dataset", "report"]


class ErrorResponse(BaseModel):
    detail: Any


# ----------------------------------------------------------------------------- santé
class ServiceHealth(BaseModel):
    status: str
    detail: str | None = None
    latency_ms: float | None = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    time: datetime
    services: dict[str, ServiceHealth]


# ----------------------------------------------------------------------------- données (M1)
class KpiResponse(BaseModel):
    source: Source
    kpis: dict[str, Any]


class HistoryPoint(BaseModel):
    period: str
    total_internet: float


class HistoryResponse(BaseModel):
    source: Source
    complete: bool = Field(description="False si la série vient des rapports M2 (partielle)")
    points: list[HistoryPoint]


class UploadResponse(BaseModel):
    passed: bool
    checks: list[dict[str, Any]]
    n_quarters: int
    first_period: str | None
    last_period: str | None
    saved: bool


# ----------------------------------------------------------------------------- prévisions (M2)
class ForecastPoint(BaseModel):
    period: str
    horizon: int
    prediction: float


class ForecastResponse(BaseModel):
    status: str
    model: str
    version: str
    registered_name: str
    run_id: str | None
    origin: str | None = Field(description="Dernier trimestre observé (fin d'entraînement)")
    dataset_sha256: str | None
    horizon: int
    serving_source: Literal["mlflow", "portable", "report"]
    fallback_reasons: list[str]
    predictions: list[ForecastPoint]


class PredictionRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    target_period: str
    origin_period: str | None
    horizon: int
    value: float
    model_family: str
    model_version: str
    run_id: str | None
    serving_source: str


# ----------------------------------------------------------------------------- modèles
class ModelVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    family: str
    registered_name: str
    version: str
    run_id: str | None
    role: str | None
    validation_mape: float | None
    validation_rmse: float | None
    is_active: bool
    activated_at: datetime | None


class ModelComparison(BaseModel):
    validation: list[dict[str, Any]]
    test: list[dict[str, Any]]
    policy: dict[str, Any]
    latest_decision: dict[str, Any]


# ----------------------------------------------------------------------------- pipeline
class PipelineRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    flow_run_id: str | None
    status: str
    force_retrain: bool
    decision: str | None
    error: str | None
    started_at: datetime
    finished_at: datetime | None


class PipelineTrigger(BaseModel):
    force_retrain: bool = False


# ----------------------------------------------------------------------------- monitoring
class ActualIn(BaseModel):
    period: str = Field(examples=["2026Q4"])
    value: float = Field(gt=0, description="Parc total Q en abonnements")

    @field_validator("period")
    @classmethod
    def _period(cls, v: str) -> str:
        import re

        v = v.strip().upper()
        if not re.fullmatch(r"\d{4}Q[1-4]", v):
            raise ValueError("Format attendu : YYYYQn (ex. 2026Q4)")
        return v


class ForecastErrorOut(BaseModel):
    period: str
    horizon: int
    model: str
    version: str
    origin: str | None = None
    predicted: float
    actual: float
    error: float
    ape: float
    source: str | None = None


class ActualResult(BaseModel):
    period: str
    evaluated_predictions: int
    errors: list[ForecastErrorOut]


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    level: str
    kind: str
    message: str
    period: str | None
    resolved: bool
    resolved_at: datetime | None


class MonitoringSummary(BaseModel):
    thresholds: dict[str, float]
    metrics: dict[str, Any]
    open_alerts: int
    n_predictions: int
    n_actuals: int
    errors: list[ForecastErrorOut]
