"""Serving du modèle approuvé (Membre 2) et retour arrière.

Source des prévisions, dans l'ordre (SERVING_MODE=auto) :
  1. mlflow   : registre MLflow (src.models.serving.predict pour le champion M2) ;
  2. portable : modèles exportés par M2 dans delivery/models/<famille> ;
  3. report   : prévisions pré-calculées par M2 (reports/ml/future_predictions.csv).
La source réellement utilisée est toujours renvoyée et stockée.

M3 ne réentraîne rien : le retour arrière change uniquement la version servie par l'API
(table model_versions), sans toucher aux alias MLflow gérés par la gouvernance M2.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import DELIVERY_DIR, ML_REPORTS_DIR, MLFLOW_TRACKING_URI, ROOT, SERVING_MODE
from backend.database import Alert, ModelVersion, Prediction

ACTIVE_MODEL_PATH = ML_REPORTS_DIR / "active_model.json"
DELIVERY_MANIFEST_PATH = DELIVERY_DIR / "delivery_manifest.json"
FUTURE_PREDICTIONS_PATH = ML_REPORTS_DIR / "future_predictions.csv"
SERVING_ORDER = ("mlflow", "portable", "report")


class ServingError(RuntimeError):
    pass


class RollbackError(RuntimeError):
    pass


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def active_manifest() -> dict:
    return _read_json(ACTIVE_MODEL_PATH)


def delivery_manifest() -> dict:
    return _read_json(DELIVERY_MANIFEST_PATH)


# --------------------------------------------------------------------------- registre local
def _validation_metrics() -> dict[str, dict]:
    """Métriques de validation par famille (configuration optimisée prioritaire)."""
    out: dict[str, dict] = {}
    for name in ("validation_global_metrics.csv", "selected_global_metrics.csv"):
        path = ML_REPORTS_DIR / name
        if not path.exists():
            continue
        for row in pd.read_csv(path).to_dict("records"):
            family = str(row["model"]).removesuffix("_Optimized")
            out[family] = {"MAPE": row.get("MAPE"), "RMSE": row.get("RMSE")}
    return out


def sync_registry(db: Session) -> None:
    """Enregistre les versions livrées par M2 et active le champion si rien n'est actif."""
    active = active_manifest()
    delivery = delivery_manifest()
    metrics = _validation_metrics()
    roles = {
        (active[r]["registered_name"], str(active[r]["version"])): r
        for r in ("champion", "challenger")
        if r in active
    }

    entries = list(delivery.get("models", []))
    for r in ("champion", "challenger"):
        if r in active and not any(
            e["registered_name"] == active[r]["registered_name"] and str(e["version"]) == str(active[r]["version"])
            for e in entries
        ):
            entries.append(active[r])

    for e in entries:
        key = (e["registered_name"], str(e["version"]))
        mv = db.scalar(
            select(ModelVersion).where(
                ModelVersion.registered_name == key[0], ModelVersion.version == key[1]
            )
        )
        m = metrics.get(e["family"], {})
        if mv is None:
            mv = ModelVersion(family=e["family"], registered_name=key[0], version=key[1])
            db.add(mv)
        mv.run_id = e.get("run_id")
        mv.role = roles.get(key)
        mv.validation_mape = _finite(m.get("MAPE"))
        mv.validation_rmse = _finite(m.get("RMSE"))
    db.flush()

    if db.scalar(select(ModelVersion).where(ModelVersion.is_active.is_(True))) is None:
        champion = db.scalar(select(ModelVersion).where(ModelVersion.role == "champion"))
        if champion is not None:
            champion.is_active = True
            champion.activated_at = datetime.now(timezone.utc)
    db.commit()


def _finite(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def get_active_version(db: Session) -> ModelVersion:
    mv = db.scalar(select(ModelVersion).where(ModelVersion.is_active.is_(True)))
    if mv is None:
        raise ServingError("Aucun modèle approuvé n'est actif.")
    return mv


def list_versions(db: Session) -> list[ModelVersion]:
    return list(db.scalars(select(ModelVersion).order_by(ModelVersion.validation_mape.is_(None), ModelVersion.validation_mape)))


def activate_version(db: Session, version_id: int, reason: str = "activation manuelle") -> ModelVersion:
    target = db.get(ModelVersion, version_id)
    if target is None:
        raise RollbackError(f"Version {version_id} introuvable.")
    previous = db.scalar(select(ModelVersion).where(ModelVersion.is_active.is_(True)))
    if previous is not None and previous.id == target.id:
        return target
    if previous is not None:
        previous.is_active = False
    target.is_active = True
    target.activated_at = datetime.now(timezone.utc)
    db.add(
        Alert(
            level="info",
            kind="rollback",
            message=(
                f"Modèle servi : {previous.family + ' v' + previous.version if previous else 'aucun'}"
                f" → {target.family} v{target.version} ({reason})."
            ),
        )
    )
    db.commit()
    return target


def rollback(db: Session) -> ModelVersion:
    """Revient à la dernière version servie avant l'actuelle (sinon au challenger M2)."""
    current = get_active_version(db)
    previous = db.scalar(
        select(ModelVersion)
        .where(ModelVersion.id != current.id, ModelVersion.activated_at.is_not(None))
        .order_by(ModelVersion.activated_at.desc())
    )
    if previous is None:
        previous = db.scalar(
            select(ModelVersion).where(ModelVersion.id != current.id, ModelVersion.role == "challenger")
        )
    if previous is None:
        raise RollbackError("Aucune version antérieure vers laquelle revenir.")
    return activate_version(db, previous.id, reason="retour arrière")


# --------------------------------------------------------------------------- serving
def _mlflow_available() -> bool:
    return bool(MLFLOW_TRACKING_URI) or (ROOT / "mlflow" / "mlflow.db").exists()


def _frame_to_points(df: pd.DataFrame, horizon: int) -> list[dict]:
    df = df[df["horizon"] <= horizon].sort_values("horizon")
    points = [
        {"period": str(r.period), "horizon": int(r.horizon), "prediction": float(r.prediction)}
        for r in df.itertuples(index=False)
    ]
    if len(points) != horizon or any(not math.isfinite(p["prediction"]) or p["prediction"] <= 0 for p in points):
        raise ServingError("Prévisions invalides ou incomplètes.")
    return points


def _predict_mlflow(mv: ModelVersion, horizon: int) -> list[dict]:
    if not _mlflow_available():
        raise ServingError("registre MLflow non configuré")
    champion = active_manifest().get("champion", {})
    if mv.registered_name == champion.get("registered_name") and mv.version == str(champion.get("version")):
        from src.models.serving import predict  # contrat M2 -> M3

        return predict(horizon=horizon)["predictions"]

    import mlflow.pyfunc
    from src.models.serving import configure_tracking

    configure_tracking()
    model = mlflow.pyfunc.load_model(f"models:/{mv.registered_name}/{mv.version}")
    return _frame_to_points(model.predict(pd.DataFrame({"horizon": [horizon]})), horizon)


def _predict_portable(mv: ModelVersion, horizon: int) -> list[dict]:
    entry = next(
        (
            m
            for m in delivery_manifest().get("models", [])
            if m["registered_name"] == mv.registered_name and str(m["version"]) == mv.version
        ),
        None,
    )
    if entry is None:
        raise ServingError("version absente du manifeste de livraison")
    path = DELIVERY_DIR / entry["relative_path"]
    if not path.exists():
        raise ServingError(f"artefact portable absent ({entry['relative_path']})")
    import mlflow.pyfunc

    model = mlflow.pyfunc.load_model(str(path))
    return _frame_to_points(model.predict(pd.DataFrame({"horizon": [horizon]})), horizon)


def _predict_report(mv: ModelVersion, horizon: int) -> list[dict]:
    if not FUTURE_PREDICTIONS_PATH.exists():
        raise ServingError("rapport future_predictions.csv absent")
    df = pd.read_csv(FUTURE_PREDICTIONS_PATH)
    df = df[df["model"] == mv.family]
    if df.empty:
        raise ServingError(f"aucune prévision pré-calculée pour {mv.family}")
    return _frame_to_points(df, horizon)


_BACKENDS = {"mlflow": _predict_mlflow, "portable": _predict_portable, "report": _predict_report}


def forecast(db: Session, horizon: int) -> dict:
    """Prévision de Q sur 1..horizon trimestres avec le modèle actif ; résultat historisé."""
    if isinstance(horizon, bool) or not isinstance(horizon, int) or not 1 <= horizon <= 4:
        raise ValueError("L'horizon doit être un entier entre 1 et 4.")

    mv = get_active_version(db)
    order = SERVING_ORDER if SERVING_MODE == "auto" else (SERVING_MODE,)
    failures: list[str] = []
    for source in order:
        try:
            points = _BACKENDS[source](mv, horizon)
            break
        except Exception as exc:  # noqa: BLE001 - on passe à la source suivante
            failures.append(f"{source}: {exc}")
    else:
        raise ServingError("Aucune source de prévision disponible — " + " | ".join(failures))

    manifest = active_manifest()
    origin = manifest.get("training_end")
    dataset_sha = manifest.get("dataset_sha256")
    _store_predictions(db, mv, points, source, origin, dataset_sha)

    if failures and SERVING_MODE == "auto":
        _raise_serving_alert(db, source, failures)

    return {
        "status": "success",
        "model": mv.family,
        "version": mv.version,
        "registered_name": mv.registered_name,
        "run_id": mv.run_id,
        "origin": origin,
        "dataset_sha256": dataset_sha,
        "horizon": horizon,
        "serving_source": source,
        "fallback_reasons": failures,
        "predictions": points,
    }


def _store_predictions(db, mv, points, source, origin, dataset_sha) -> None:
    for p in points:
        exists = db.scalar(
            select(Prediction.id).where(
                Prediction.target_period == p["period"],
                Prediction.horizon == p["horizon"],
                Prediction.model_family == mv.family,
                Prediction.model_version == mv.version,
                Prediction.origin_period == origin,
                Prediction.serving_source == source,
            )
        )
        if exists is None:
            db.add(
                Prediction(
                    target_period=p["period"],
                    origin_period=origin,
                    horizon=p["horizon"],
                    value=p["prediction"],
                    model_family=mv.family,
                    model_version=mv.version,
                    run_id=mv.run_id,
                    dataset_sha256=dataset_sha,
                    serving_source=source,
                )
            )
    db.commit()


def _raise_serving_alert(db: Session, source: str, failures: list[str]) -> None:
    open_alert = db.scalar(
        select(Alert).where(Alert.kind == "serving", Alert.resolved.is_(False))
    )
    if open_alert is None:
        db.add(
            Alert(
                level="warning",
                kind="serving",
                message=f"Serving en mode dégradé (source : {source}). " + " | ".join(failures),
            )
        )
        db.commit()


def model_comparison() -> dict:
    """Tableaux de comparaison produits par M2 (validation et test final)."""
    out = {}
    for key, name in (("validation", "selected_global_metrics.csv"), ("test", "test_global_metrics.csv")):
        path = ML_REPORTS_DIR / name
        out[key] = pd.read_csv(path).to_dict("records") if path.exists() else []
    out["policy"] = active_manifest().get("promotion_policy", {})
    out["latest_decision"] = active_manifest().get("latest_decision", {})
    return out


# ----------------------------------------------------------------------------- pages M2
def _csv_records(name: str) -> list[dict]:
    path = ML_REPORTS_DIR / name
    if not path.exists():
        return []
    df = pd.read_csv(path)
    return df.astype(object).where(df.notna(), None).to_dict("records")


def model_details() -> dict:
    """Rapports de M2 pour les pages Prévisions et Comparaison des modèles."""
    return {
        "future_predictions": _csv_records("future_predictions.csv"),
        "test_predictions": _csv_records("test_predictions.csv"),
        "validation_by_horizon": _csv_records("selected_metrics_by_horizon.csv"),
        "test_by_horizon": _csv_records("test_metrics_by_horizon.csv"),
        "optimization": _csv_records("optimization_comparison.csv"),
    }


def model_xai() -> dict:
    """Explications SHAP / LIME et Model Card du champion (M2)."""
    card_path = ML_REPORTS_DIR / "xai" / "model_card.json"
    return {
        "model_card": json.loads(card_path.read_text(encoding="utf-8")) if card_path.exists() else {},
        "shap_global": _csv_records("xai/shap_global_importance.csv"),
        "shap_local": _csv_records("xai/shap_local_explanation.csv"),
        "shap_lime": _csv_records("xai/shap_lime_comparison.csv"),
    }
