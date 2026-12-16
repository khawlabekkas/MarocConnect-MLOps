"""Monitoring des erreurs : quand une valeur réelle arrive, on évalue les prévisions servies."""
from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.config import ALERT_CRITICAL_APE, ALERT_WARNING_APE, ML_REPORTS_DIR
from backend.database import ActualValue, Alert, ForecastError, Prediction
from src.monitoring.metrics import classify_ape, forecast_error, summarize


def record_actual(db: Session, period: str, value: float, source: str = "manual") -> list[ForecastError]:
    """Enregistre (ou corrige) une valeur réelle et calcule les erreurs des prévisions concernées."""
    period = str(pd.Period(period, freq="Q"))  # normalise et valide le format YYYYQn
    actual = db.scalar(select(ActualValue).where(ActualValue.period == period))
    if actual is None:
        actual = ActualValue(period=period, value=float(value), source=source)
        db.add(actual)
    elif actual.value != float(value):
        actual.value = float(value)
        actual.source = source
        actual.received_at = datetime.now(timezone.utc)
        # Valeur corrigée : on recalcule toutes les erreurs de la période.
        for fe in db.scalars(select(ForecastError).where(ForecastError.period == period)):
            db.delete(fe)
    db.flush()
    return _evaluate_period(db, period, actual.value)


def _evaluate_period(db: Session, period: str, actual_value: float) -> list[ForecastError]:
    evaluated = select(ForecastError.prediction_id)
    pending = db.scalars(
        select(Prediction).where(Prediction.target_period == period, Prediction.id.not_in(evaluated))
    ).all()
    created = []
    for p in pending:
        e = forecast_error(p.value, actual_value)
        fe = ForecastError(
            prediction_id=p.id,
            period=period,
            horizon=p.horizon,
            model_family=p.model_family,
            model_version=p.model_version,
            predicted=p.value,
            actual=actual_value,
            error=e["error"],
            ape=e["ape"],
        )
        db.add(fe)
        created.append(fe)
        level = classify_ape(e["ape"], ALERT_WARNING_APE, ALERT_CRITICAL_APE)
        if level and p.serving_source != "simulation":
            db.add(
                Alert(
                    level=level,
                    kind="forecast_error",
                    period=period,
                    message=(
                        f"{period} (H{p.horizon}) : erreur de {e['ape']:.2f} % "
                        f"pour {p.model_family} v{p.model_version} "
                        f"(prévu {p.value:,.0f}, réel {actual_value:,.0f})."
                    ),
                )
            )
    db.commit()
    return created


def sync_actuals(db: Session, points: list[dict], source: str) -> int:
    """Importe les valeurs réelles du dataset M1 ; ne traite que les nouvelles ou modifiées."""
    known = dict(db.execute(select(ActualValue.period, ActualValue.value)).all())
    n = 0
    for p in points:
        if known.get(p["period"]) != p["total_internet"]:
            record_actual(db, p["period"], p["total_internet"], source=source)
            n += 1
    return n


def simulate_replay(db: Session, model_family: str) -> dict:
    """Rejoue le test final de M2 (2024Q4 → 2026Q3) comme si les valeurs réelles arrivaient.

    Les prévisions rejouées sont marquées serving_source='simulation' et n'émettent pas d'alerte,
    pour rester séparées du monitoring de production (consigne de soutenance).
    """
    path = ML_REPORTS_DIR / "test_predictions.csv"
    if not path.exists():
        raise FileNotFoundError("reports/ml/test_predictions.csv absent")
    df = pd.read_csv(path)
    df = df[df["model"].str.removesuffix("_Optimized") == model_family]
    if df.empty:
        raise ValueError(f"Aucune prédiction de test pour {model_family}.")

    db.query(ForecastError).filter(
        ForecastError.prediction_id.in_(select(Prediction.id).where(Prediction.serving_source == "simulation"))
    ).delete(synchronize_session=False)
    db.query(Prediction).filter(Prediction.serving_source == "simulation").delete(synchronize_session=False)
    db.commit()

    n = 0
    for r in df.itertuples(index=False):
        pred = Prediction(
            target_period=r.period,
            origin_period=r.origin,
            horizon=int(r.horizon),
            value=float(r.prediction),
            model_family=model_family,
            model_version="test",
            serving_source="simulation",
        )
        db.add(pred)
        db.flush()
        e = forecast_error(pred.value, float(r.actual))
        db.add(
            ForecastError(
                prediction_id=pred.id,
                period=r.period,
                horizon=pred.horizon,
                model_family=model_family,
                model_version="test",
                predicted=pred.value,
                actual=float(r.actual),
                error=e["error"],
                ape=e["ape"],
            )
        )
        n += 1
    db.commit()
    return {"model": model_family, "replayed_predictions": n}


def _error_rows(db: Session, include_simulation: bool):
    q = select(ForecastError, Prediction.serving_source, Prediction.origin_period).join(
        Prediction, Prediction.id == ForecastError.prediction_id
    )
    if not include_simulation:
        q = q.where(Prediction.serving_source != "simulation")
    return db.execute(q.order_by(ForecastError.period, ForecastError.horizon)).all()


def summary(db: Session, include_simulation: bool = True) -> dict:
    rows = _error_rows(db, include_simulation)
    errors = [
        {
            "period": fe.period,
            "horizon": fe.horizon,
            "model": fe.model_family,
            "version": fe.model_version,
            "origin": origin,
            "predicted": fe.predicted,
            "actual": fe.actual,
            "error": fe.error,
            "ape": fe.ape,
            "source": source,
        }
        for fe, source, origin in rows
    ]
    stats = summarize(errors)
    open_alerts = db.scalar(select(func.count()).select_from(Alert).where(Alert.resolved.is_(False)))
    return {
        "thresholds": {"warning_ape": ALERT_WARNING_APE, "critical_ape": ALERT_CRITICAL_APE},
        "metrics": stats,
        "open_alerts": open_alerts,
        "n_predictions": db.scalar(select(func.count()).select_from(Prediction)),
        "n_actuals": db.scalar(select(func.count()).select_from(ActualValue)),
        "errors": errors[-200:],
    }


def list_alerts(db: Session, only_open: bool = False, limit: int = 100) -> list[Alert]:
    q = select(Alert).order_by(Alert.created_at.desc()).limit(limit)
    if only_open:
        q = q.where(Alert.resolved.is_(False))
    return list(db.scalars(q))


def resolve_alert(db: Session, alert_id: int) -> Alert | None:
    alert = db.get(Alert, alert_id)
    if alert is not None and not alert.resolved:
        alert.resolved = True
        alert.resolved_at = datetime.now(timezone.utc)
        db.commit()
    return alert
