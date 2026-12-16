from datetime import datetime, timezone

from fastapi import APIRouter

from backend.config import API_VERSION, DELIVERY_DIR, ML_REPORTS_DIR, MLFLOW_TRACKING_URI, PREFECT_API_URL, REPORTS_DIR
from backend.database import engine
from backend.schemas import HealthResponse
from src.monitoring.health import check_artifacts, check_database, check_mlflow, check_prefect

router = APIRouter(tags=["Santé"])


@router.get("/health", response_model=HealthResponse, summary="Santé de l'API et des services")
def health():
    services = {
        "api": {"status": "up", "detail": "FastAPI", "latency_ms": 0.0},
        "database": check_database(engine),
        "mlflow": check_mlflow(MLFLOW_TRACKING_URI),
        "prefect": check_prefect(PREFECT_API_URL),
        "artifacts": check_artifacts(
            {
                "kpi_summary": REPORTS_DIR / "kpi_summary.json",
                "active_model": ML_REPORTS_DIR / "active_model.json",
                "future_predictions": ML_REPORTS_DIR / "future_predictions.csv",
                "delivery_manifest": DELIVERY_DIR / "delivery_manifest.json",
            }
        ),
    }
    critical_down = services["database"]["status"] != "up"
    any_issue = any(s["status"] in ("down", "degraded") for s in services.values())
    return {
        "status": "degraded" if critical_down or any_issue else "ok",
        "version": API_VERSION,
        "time": datetime.now(timezone.utc),
        "services": services,
    }
