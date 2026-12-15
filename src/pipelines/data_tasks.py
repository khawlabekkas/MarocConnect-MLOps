
import sys
import json
import hashlib
import subprocess

from pathlib import Path

import pandas as pd

from prefect import task, get_run_logger

from src.features.temporal import (
    TARGET,
    build_features
)


ROOT = Path(__file__).resolve().parents[2]

RAW_PATH = ROOT / "data" / "raw" / "parc_internet.xlsx"

DATA_PATH = ROOT / "data" / "processed" / "internet_clean.csv"

VALIDATION_PATH = ROOT / "reports" / "validation_report.json"


@task(name="Verification des donnees sources")
def check_source():

    logger = get_run_logger()

    if not RAW_PATH.exists():
        raise FileNotFoundError(str(RAW_PATH))

    if RAW_PATH.stat().st_size == 0:
        raise ValueError("Fichier source vide.")

    logger.info("Fichier ANRT disponible.")

    return {
        "source": str(RAW_PATH),
        "size_bytes": RAW_PATH.stat().st_size,
        "sha256": hashlib.sha256(
            RAW_PATH.read_bytes()
        ).hexdigest()
    }


@task(name="Ingestion et preparation DVC")
def prepare_data():

    logger = get_run_logger()

    result = subprocess.run(
        [sys.executable, "-m", "dvc", "repro"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace"
    )

    if result.returncode != 0:
        raise RuntimeError(result.stderr)

    logger.info(result.stdout)

    if not DATA_PATH.exists():
        raise FileNotFoundError(str(DATA_PATH))

    return str(DATA_PATH)


@task(name="Validation des donnees")
def validate_data(data_path):

    logger = get_run_logger()

    df = pd.read_csv(data_path)

    required_columns = ["period", TARGET]

    for column in required_columns:

        if column not in df.columns:
            raise ValueError(
                f"Colonne manquante : {column}"
            )

    if df.empty:
        raise ValueError("Dataset vide.")

    if df[required_columns].isna().any().any():
        raise ValueError("Valeurs manquantes.")

    if df["period"].duplicated().any():
        raise ValueError("Trimestres dupliques.")

    if df[TARGET].le(0).any():
        raise ValueError("Valeurs cibles invalides.")

    features = build_features(df)

    if len(features) < 60:
        raise ValueError(
            "Historique insuffisant pour la validation temporelle."
        )

    if not VALIDATION_PATH.exists():
        raise FileNotFoundError(str(VALIDATION_PATH))

    validation_report = json.loads(
        VALIDATION_PATH.read_text(encoding="utf-8")
    )

    logger.info(
        f"Dataset valide : {len(df)} observations."
    )

    return {
        "status": "VALID",
        "observations": len(df),
        "supervised_observations": len(features),
        "first_period": str(features["period"].min()),
        "last_period": str(features["period"].max()),
        "validation_report": validation_report
    }


@task(name="Controle du versionnement DVC")
def check_dvc():

    logger = get_run_logger()

    result = subprocess.run(
        [sys.executable, "-m", "dvc", "status", "--json"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace"
    )

    if result.returncode != 0:
        raise RuntimeError(result.stderr)

    changes = json.loads(result.stdout)

    if changes:
        raise RuntimeError(
            f"Pipeline DVC non synchronise : {changes}"
        )

    logger.info("Donnees et pipeline DVC a jour.")

    return {
        "status": "UP_TO_DATE",
        "dataset_sha256": hashlib.sha256(
            DATA_PATH.read_bytes()
        ).hexdigest()
    }


@task(name="Detection des changements")
def detect_changes(current_hash, active_hash):

    logger = get_run_logger()

    changed = current_hash != active_hash

    logger.info(f"Dataset modifie : {changed}")

    return {
        "dataset_changed": changed,
        "current_sha256": current_hash,
        "active_sha256": active_hash
    }
