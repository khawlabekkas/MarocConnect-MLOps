"""Configuration de l'API MarocConnect (variables d'environnement, voir .env.example)."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REPORTS_DIR = ROOT / "reports"
ML_REPORTS_DIR = REPORTS_DIR / "ml"
DELIVERY_DIR = ROOT / "delivery"
CLEAN_DATA_PATH = ROOT / "data" / "processed" / "internet_clean.csv"
RAW_DATA_PATH = ROOT / "data" / "raw" / "parc_internet.xlsx"

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"sqlite:///{(ROOT / 'backend' / 'marocconnect.db').as_posix()}",
)

# Prefect / MLflow : optionnels. Sans eux, l'API reste utilisable (mode dégradé signalé).
PREFECT_API_URL = os.getenv("PREFECT_API_URL", "").rstrip("/")
MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "")

# Ordre de repli du serving : mlflow -> portable -> report.
# "auto" essaie les trois ; une valeur précise force une source unique.
SERVING_MODE = os.getenv("SERVING_MODE", "auto").lower()

# Seuils d'alerte sur l'erreur absolue en pourcentage (APE) quand une valeur réelle arrive.
ALERT_WARNING_APE = float(os.getenv("ALERT_WARNING_APE", "5"))
ALERT_CRITICAL_APE = float(os.getenv("ALERT_CRITICAL_APE", "10"))

CORS_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://localhost:8080"
    ).split(",")
    if o.strip()
]

API_VERSION = "1.0.0"
