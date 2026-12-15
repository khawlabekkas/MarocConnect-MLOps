
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from prefect import task, get_run_logger

from src.features.temporal import TARGET

from src.models.optimization import load_forecasters

from src.models.evaluation import (
    make_validation_origins,
    evaluate_model,
    summarize_global,
    summarize_by_horizon
)


ROOT = Path(__file__).resolve().parents[2]

PARAMS_PATH = ROOT / "params.yaml"


@task(name="Preparation temporelle")
def prepare_temporal_data(data_path):

    logger = get_run_logger()

    config = yaml.safe_load(
        PARAMS_PATH.read_text(encoding="utf-8")
    )["forecasting"]

    df = pd.read_csv(data_path)

    df["period"] = pd.PeriodIndex(
        df["period"],
        freq="Q"
    )

    df = df.sort_values("period").reset_index(drop=True)

    test_size = config["test"]["size"]

    development = df.iloc[:-test_size].copy()

    test = df.iloc[-test_size:].copy()

    validation = config["validation"]

    origins = make_validation_origins(
        development,
        n_splits=validation["n_splits"],
        val_size=validation["validation_size"],
        max_horizon=validation["max_horizon"]
    )

    assert development["period"].max() < test["period"].min()

    logger.info(
        f"Developpement : {len(development)} observations"
    )

    logger.info(
        f"Test reserve : {len(test)} observations"
    )

    logger.info(
        f"Origines de validation : {len(origins)}"
    )

    return {
        "development": development,
        "origins": origins,
        "config": config,
        "training_end": str(df["period"].max()),
        "test_start": str(test["period"].min()),
        "test_size": len(test),
        "dataset_sha256": hashlib.sha256(
            Path(data_path).read_bytes()
        ).hexdigest(),
        "config_sha256": hashlib.sha256(
            PARAMS_PATH.read_bytes()
        ).hexdigest()
    }


@task(name="Entrainement et evaluation")
def train_and_evaluate(temporal_data):

    logger = get_run_logger()

    forecasters = load_forecasters(PARAMS_PATH)

    development = temporal_data["development"]

    origins = temporal_data["origins"]

    config = temporal_data["config"]

    max_horizon = config["validation"]["max_horizon"]

    results = []

    for family, forecast_function in forecasters.items():

        configuration = config["models"][family]["configuration"]

        logger.info(
            f"Evaluation du modele : {configuration}"
        )

        predictions = evaluate_model(
            model_name=configuration,
            forecast_function=forecast_function,
            dev_raw=development,
            origins=origins,
            max_horizon=max_horizon
        )

        predictions["family"] = family

        results.append(predictions)

    all_predictions = pd.concat(
        results,
        ignore_index=True
    )

    expected_count = (
        len(forecasters)
        * len(origins)
        * max_horizon
    )

    assert len(all_predictions) == expected_count

    assert np.isfinite(
        all_predictions["prediction"]
    ).all()

    assert all_predictions["prediction"].gt(0).all()

    logger.info(
        f"{len(all_predictions)} predictions generees."
    )

    return all_predictions


@task(name="Calcul des metriques")
def calculate_validation_metrics(predictions):

    logger = get_run_logger()

    global_metrics = summarize_global(predictions)

    horizon_metrics = summarize_by_horizon(predictions)

    ranking = global_metrics.sort_values(
        "MAPE"
    ).reset_index(drop=True)

    logger.info(
        f"Meilleur modele : {ranking.iloc[0]['model']}"
    )

    logger.info(
        f"MAPE : {ranking.iloc[0]['MAPE']:.4f} %"
    )

    return {
        "global_metrics": ranking,
        "horizon_metrics": horizon_metrics
    }


@task(name="Verification de la validation commune")
def verify_common_validation(predictions):

    logger = get_run_logger()

    keys = [
        "fold",
        "origin",
        "period",
        "horizon",
        "actual"
    ]

    groups = list(predictions.groupby("model"))

    if len(groups) != 6:
        raise ValueError("Six modeles attendus.")

    reference = (
        groups[0][1][keys]
        .sort_values(keys)
        .reset_index(drop=True)
    )

    if reference.duplicated().any():
        raise ValueError("Fenetres de validation dupliquees.")

    for model_name, group in groups:

        current = (
            group[keys]
            .sort_values(keys)
            .reset_index(drop=True)
        )

        pd.testing.assert_frame_equal(
            reference,
            current
        )

        logger.info(
            f"{model_name} : validation commune OK"
        )

    fingerprint = hashlib.sha256(
        reference.to_csv(index=False).encode("utf-8")
    ).hexdigest()

    return {
        "common_validation": True,
        "models": len(groups),
        "predictions_per_model": len(reference),
        "validation_sha256": fingerprint
    }


@task(name="Reevaluation du champion actuel")
def evaluate_incumbent(temporal_data):

    import json
    import tempfile
    import mlflow

    from mlflow.tracking import MlflowClient

    from src.models.serving import (
        get_active_model,
        configure_tracking
    )

    logger = get_run_logger()

    configure_tracking()

    active = get_active_model()

    champion = active["champion"]

    family = champion["family"]

    model = mlflow.pyfunc.load_model(
        champion["version_uri"]
    )

    wrapper = model.unwrap_python_model()

    config = temporal_data["config"]

    incumbent_config = yaml.safe_load(
        yaml.safe_dump({"forecasting": config})
    )

    model_config = incumbent_config[
        "forecasting"
    ]["models"][family]

    state = wrapper.state

    if family == "Ridge":

        model_config["params"] = {
            "alpha": float(
                state["model"].named_steps["ridge"].alpha
            )
        }

    elif family in ["Random_Forest", "XGBoost"]:

        original_params = state["model"].get_params()

        model_config["params"] = {
            key: original_params[key]
            for key in model_config["params"]
        }

    elif family == "Holt_Winters":

        fitted_model = state["model"].model

        model_config["params"] = {
            "trend": fitted_model.trend,
            "seasonal": fitted_model.seasonal,
            "damped_trend": fitted_model.damped_trend,
            "seasonal_periods": fitted_model.seasonal_periods,
            "scale": state["scale"]
        }

    with tempfile.TemporaryDirectory() as directory:

        path = Path(directory) / "incumbent.yaml"

        path.write_text(
            yaml.safe_dump(incumbent_config),
            encoding="utf-8"
        )

        forecast_function = load_forecasters(path)[family]

        predictions = evaluate_model(
            model_name="Incumbent",
            forecast_function=forecast_function,
            dev_raw=temporal_data["development"],
            origins=temporal_data["origins"],
            max_horizon=config["validation"]["max_horizon"]
        )

    metrics = summarize_global(predictions).iloc[0]

    logger.info(
        f"Champion reevalue : {family}"
    )

    return {
        "metrics": {
            metric: float(metrics[metric])
            for metric in ["MAE", "RMSE", "MAPE", "R2"]
        },
        "predictions": predictions
    }
