
import json
import os
import tempfile

from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import mlflow
import mlflow.pyfunc

from prefect import task, get_run_logger
from mlflow.tracking import MlflowClient

from src.models.governance import (
    PROMOTION_POLICY,
    evaluate_promotion
)

from src.models.serving import get_active_model

from src.pipelines.registry_tasks import configure_mlflow


ROOT = Path(__file__).resolve().parents[2]

REPORTS_DIR = ROOT / "reports" / "ml"

ACTIVE_MODEL_PATH = REPORTS_DIR / "active_model.json"


@task(name="Selection du meilleur challenger")
def select_challenger(
    metrics,
    temporal_data,
    incumbent_metrics
):

    logger = get_run_logger()

    active = get_active_model()

    ranking = metrics["global_metrics"].sort_values(
        "MAPE"
    ).reset_index(drop=True)

    configurations = {
        model_config["configuration"]: family
        for family, model_config
        in temporal_data["config"]["models"].items()
    }

    ranking["family"] = ranking["model"].map(
        configurations
    )

    if ranking["family"].isna().any():
        raise ValueError("Configuration inconnue.")

    candidate = ranking.iloc[0]

    candidate_metrics = {
        metric: float(candidate[metric])
        for metric in ["MAE", "RMSE", "MAPE", "R2"]
    }

    logger.info(
        f"Champion actuel : {active['champion']['family']}"
    )

    logger.info(
        f"Meilleur candidat : {candidate['family']}"
    )

    return {
        "family": candidate["family"],
        "configuration": candidate["model"],
        "candidate_metrics": candidate_metrics,
        "champion_metrics": incumbent_metrics,
        "current_champion": active["champion"]
    }


@task(name="Controle du modele candidat")
def validate_candidate(candidate):

    logger = get_run_logger()

    configure_mlflow()

    client = MlflowClient()

    version = client.get_model_version(
        candidate["registered_name"],
        candidate["version"]
    )

    run = client.get_run(
        candidate["run_id"]
    )

    registry_available = (
        version.status == "READY"
    )

    traceability_valid = (
        version.run_id == candidate["run_id"]
        and run.data.tags.get("dataset_sha256")
            == candidate["dataset_sha256"]
        and run.data.tags.get("config_sha256")
            == candidate["config_sha256"]
    )

    model = mlflow.pyfunc.load_model(
        candidate["model_uri"]
    )

    valid_predictions = True

    for horizon in [1, 2, 3, 4]:

        forecasts = model.predict(
            pd.DataFrame({"horizon": [horizon]})
        )

        expected_periods = [
            str(
                pd.Period(
                    candidate["training_end"],
                    freq="Q"
                ) + h
            )
            for h in range(1, horizon + 1)
        ]

        valid = (
            len(forecasts) == horizon
            and forecasts["horizon"].tolist()
                == list(range(1, horizon + 1))
            and forecasts["period"].tolist()
                == expected_periods
            and np.isfinite(forecasts["prediction"]).all()
            and forecasts["prediction"].gt(0).all()
        )

        valid_predictions = (
            valid_predictions and bool(valid)
        )

    checks = {
        "registry_available": bool(registry_available),
        "traceability_valid": bool(traceability_valid),
        "valid_predictions": bool(valid_predictions)
    }

    checks["eligible"] = all(checks.values())

    logger.info(f"Controles du candidat : {checks}")

    return checks


@task(name="Decision Champion Challenger")
def decide_promotion(
    selection,
    candidate_checks,
    validation_check
):

    logger = get_run_logger()

    decision = evaluate_promotion(
        champion_metrics=selection["champion_metrics"],
        challenger_metrics=selection["candidate_metrics"],
        common_validation=validation_check[
            "common_validation"
        ],
        valid_predictions=candidate_checks[
            "valid_predictions"
        ],
        registry_available=candidate_checks[
            "registry_available"
        ],
        traceability_valid=candidate_checks[
            "traceability_valid"
        ]
    )

    logger.info(
        f"Decision : {decision['decision']}"
    )

    logger.info(
        f"Amelioration relative : "
        f"{decision['relative_improvement_pct']:.2f} %"
    )

    return decision


@task(name="Promotion conditionnelle du modele")
def apply_promotion(
    candidate,
    selection,
    decision
):

    logger = get_run_logger()

    active = get_active_model()

    if not decision["approved"]:

        logger.info("Champion actuel conserve.")

        return {
            "status": "KEEP_CHAMPION",
            "champion": active["champion"]
        }

    configure_mlflow()

    client = MlflowClient()

    previous = active["champion"]

    expected = selection["current_champion"]

    if (
        previous["registered_name"]
            != expected["registered_name"]
        or previous["version"] != expected["version"]
    ):
        raise RuntimeError(
            "Le champion a change pendant le pipeline."
        )

    new_champion = {
        "family": candidate["family"],
        "configuration": candidate["configuration"],
        "registered_name": candidate["registered_name"],
        "version": candidate["version"],
        "alias": "champion",
        "model_uri": (
            f"models:/{candidate['registered_name']}@champion"
        ),
        "version_uri": candidate["model_uri"],
        "run_id": candidate["run_id"],
        "validation_run_id": candidate["validation_run_id"],
        "validation_metrics": selection["candidate_metrics"]
    }

    updated = dict(active)

    updated.update({
        "status": "ACTIVE",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "champion": new_champion,
        "previous_champion": previous,
        "challenger": None,
        "dataset_sha256": candidate["dataset_sha256"],
        "config_sha256": candidate["config_sha256"],
        "training_end": candidate["training_end"],
        "latest_decision": decision,
        "xai_status": "REQUIRES_UPDATE"
    })

    temporary_path = None

    same_family = (
        previous["registered_name"]
        == candidate["registered_name"]
    )

    try:

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=REPORTS_DIR,
            suffix=".tmp",
            delete=False
        ) as file:

            temporary_path = Path(file.name)

            json.dump(
                updated,
                file,
                indent=4,
                ensure_ascii=False,
                allow_nan=False
            )

        client.set_registered_model_alias(
            candidate["registered_name"],
            "champion",
            candidate["version"]
        )

        if not same_family:

            client.delete_registered_model_alias(
                previous["registered_name"],
                "champion"
            )

        os.replace(
            temporary_path,
            ACTIVE_MODEL_PATH
        )

    except Exception:

        client.set_registered_model_alias(
            previous["registered_name"],
            "champion",
            previous["version"]
        )

        if not same_family:

            client.delete_registered_model_alias(
                candidate["registered_name"],
                "champion"
            )

        raise

    finally:

        if temporary_path is not None:

            temporary_path.unlink(missing_ok=True)

    logger.info(
        f"Nouveau champion : {candidate['family']} "
        f"version {candidate['version']}"
    )

    return {
        "status": "PROMOTE_CHALLENGER",
        "champion": new_champion
    }
