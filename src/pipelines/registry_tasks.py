
import os
import json
import tempfile

from pathlib import Path

import numpy as np
import pandas as pd
import mlflow
import mlflow.pyfunc

from prefect import task, get_run_logger

from mlflow.tracking import MlflowClient

from src.features.temporal import (
    TARGET,
    FEATURES,
    build_features
)

from src.models.registry import MarocConnectModel

from src.models.optimization import (
    build_growth_training_data
)

from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline

from xgboost import XGBRegressor
from statsmodels.tsa.holtwinters import ExponentialSmoothing


ROOT = Path(__file__).resolve().parents[2]

REPORTS_DIR = ROOT / "reports" / "ml"

EXPERIMENT_NAME = "MarocConnect_Forecasting"


def configure_mlflow():

    tracking_uri = os.getenv(
        "MLFLOW_TRACKING_URI",
        f"sqlite:///{(ROOT / 'mlflow' / 'mlflow.db').as_posix()}"
    )

    mlflow.set_tracking_uri(tracking_uri)

    mlflow.set_experiment(EXPERIMENT_NAME)

    return tracking_uri


@task(name="Enregistrement des experiences MLflow")
def log_validation_runs(
    temporal_data,
    predictions,
    metrics,
    validation_check
):

    logger = get_run_logger()

    configure_mlflow()

    config = temporal_data["config"]

    global_metrics = metrics["global_metrics"]

    horizon_metrics = metrics["horizon_metrics"]

    run_ids = {}

    for family, model_config in config["models"].items():

        configuration = model_config["configuration"]

        model_metrics = global_metrics.loc[
            global_metrics["model"] == configuration
        ].iloc[0]

        model_predictions = predictions.loc[
            predictions["model"] == configuration
        ].copy()

        model_horizons = horizon_metrics.loc[
            horizon_metrics["model"] == configuration
        ].copy()

        with mlflow.start_run(
            run_name=f"{configuration}_Prefect_Validation"
        ) as run:

            mlflow.log_params(
                model_config["params"]
            )

            mlflow.log_metrics({
                metric: float(model_metrics[metric])
                for metric in ["MAE", "RMSE", "MAPE", "R2"]
                if np.isfinite(model_metrics[metric])
            })

            for _, row in model_horizons.iterrows():

                horizon = int(row["horizon"])

                for metric in ["MAE", "RMSE", "MAPE", "R2"]:

                    if np.isfinite(row[metric]):

                        mlflow.log_metric(
                            f"{metric}_H{horizon}",
                            float(row[metric])
                        )

            mlflow.set_tags({
                "project": "MarocConnect",
                "orchestrator": "Prefect",
                "phase": "automated_validation",
                "family": family,
                "configuration": configuration,
                "evaluation_set": "validation",
                "dataset_sha256": temporal_data["dataset_sha256"],
                "config_sha256": temporal_data["config_sha256"],
                "validation_sha256": validation_check[
                    "validation_sha256"
                ],
                "test_used_for_selection": "false"
            })

            with tempfile.TemporaryDirectory() as directory:

                directory = Path(directory)

                predictions_path = (
                    directory / "validation_predictions.csv"
                )

                horizons_path = (
                    directory / "validation_metrics_by_horizon.csv"
                )

                model_predictions.to_csv(
                    predictions_path,
                    index=False
                )

                model_horizons.to_csv(
                    horizons_path,
                    index=False
                )

                mlflow.log_artifact(
                    str(predictions_path)
                )

                mlflow.log_artifact(
                    str(horizons_path)
                )

            run_ids[family] = run.info.run_id

            logger.info(
                f"{configuration} : {run.info.run_id}"
            )

    return run_ids


def fit_final_candidate(family, history, config):

    model_config = config["models"][family]

    params = dict(model_config["params"])

    history = history[["period", TARGET]].copy()

    history["period"] = pd.PeriodIndex(
        history["period"],
        freq="Q"
    )

    history = history.sort_values(
        "period"
    ).reset_index(drop=True)

    state = {"family": family}

    if family == "Naive":

        state["last_value"] = float(
            history[TARGET].iloc[-1]
        )

    elif family == "Seasonal_Naive":

        state["seasonal_values"] = (
            history[TARGET].iloc[-4:].tolist()
        )

    elif family == "Holt_Winters":

        scale = params.pop("scale", 1_000_000)

        series = (
            history[TARGET].to_numpy(dtype=float)
            / scale
        )

        state["model"] = ExponentialSmoothing(
            series,
            initialization_method="estimated",
            **params
        ).fit(optimized=True)

        state["scale"] = scale

    elif family == "Ridge":

        features = build_features(history)

        X = features[FEATURES]

        y = features[TARGET]

        model = Pipeline([
            ("scaler", StandardScaler()),
            ("ridge", Ridge(**params))
        ])

        model.fit(X, y)

        state["model"] = model

    elif family in ["Random_Forest", "XGBoost"]:

        X, y = build_growth_training_data(history)

        if family == "Random_Forest":

            model = RandomForestRegressor(**params)

        else:

            model = XGBRegressor(**params)

        model.fit(X, y)

        state["model"] = model

    else:

        raise ValueError(
            f"Modele non supporte : {family}"
        )

    return MarocConnectModel(
        state=state,
        history=history
    )


@task(name="Enregistrement du modele candidat")
def register_candidate(
    family,
    data_path,
    temporal_data,
    validation_run_id
):

    logger = get_run_logger()

    configure_mlflow()

    config = temporal_data["config"]

    history = pd.read_csv(data_path)

    model = fit_final_candidate(
        family,
        history,
        config
    )

    input_example = pd.DataFrame({
        "horizon": [4]
    })

    forecasts = model.forecast(4)

    assert len(forecasts) == 4

    assert np.isfinite(
        forecasts["prediction"]
    ).all()

    assert forecasts["prediction"].gt(0).all()

    signature = mlflow.models.infer_signature(
        input_example,
        forecasts
    )

    registry_manifest = json.loads(
        (REPORTS_DIR / "registry_manifest.json")
        .read_text(encoding="utf-8")
    )

    dependencies = registry_manifest["dependencies"]

    registered_name = f"MarocConnect_{family}"

    with mlflow.start_run(
        run_name=f"{family}_Prefect_Registry"
    ) as run:

        mlflow.set_tags({
            "project": "MarocConnect",
            "orchestrator": "Prefect",
            "phase": "automated_registry",
            "family": family,
            "dataset_sha256": temporal_data["dataset_sha256"],
            "config_sha256": temporal_data["config_sha256"],
            "training_end": temporal_data["training_end"],
            "validation_run_id": validation_run_id,
            "governance_role": "candidate"
        })

        mlflow.log_params(
            config["models"][family]["params"]
        )

        model_info = mlflow.pyfunc.log_model(
            name="model",
            python_model=model,
            signature=signature,
            input_example=input_example,
            pip_requirements=dependencies,
            code_paths=[str(ROOT / "src")]
        )

        registered = mlflow.register_model(
            model_uri=model_info.model_uri,
            name=registered_name
        )

        result = {
            "family": family,
            "configuration": config["models"][family][
                "configuration"
            ],
            "registered_name": registered_name,
            "version": str(registered.version),
            "run_id": run.info.run_id,
            "validation_run_id": validation_run_id,
            "model_uri": (
                f"models:/{registered_name}/{registered.version}"
            ),
            "dataset_sha256": temporal_data["dataset_sha256"],
            "config_sha256": temporal_data["config_sha256"],
            "training_end": temporal_data["training_end"]
        }

    logger.info(
        f"{registered_name} version {registered.version}"
    )

    return result
