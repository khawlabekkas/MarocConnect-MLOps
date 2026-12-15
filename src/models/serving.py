
import os
import json

from pathlib import Path
from numbers import Integral
from functools import lru_cache

import numpy as np
import pandas as pd
import mlflow
import mlflow.pyfunc

from mlflow.tracking import MlflowClient


ROOT = Path(__file__).resolve().parents[2]

ACTIVE_MODEL_PATH = (
    ROOT / "reports" / "ml" / "active_model.json"
)


def configure_tracking():

    default_uri = (
        f"sqlite:///{(ROOT / 'mlflow' / 'mlflow.db').as_posix()}"
    )

    tracking_uri = os.getenv(
        "MLFLOW_TRACKING_URI",
        default_uri
    )

    mlflow.set_tracking_uri(tracking_uri)

    return tracking_uri


def get_active_model():

    manifest = json.loads(
        ACTIVE_MODEL_PATH.read_text(encoding="utf-8")
    )

    if manifest["status"] != "ACTIVE":
        raise RuntimeError("Aucun modèle actif disponible.")

    return manifest


@lru_cache(maxsize=2)
def load_model(tracking_uri, model_uri):

    mlflow.set_tracking_uri(tracking_uri)

    return mlflow.pyfunc.load_model(model_uri)


def predict(horizon=4):

    if (
        isinstance(horizon, bool)
        or not isinstance(horizon, Integral)
        or horizon not in [1, 2, 3, 4]
    ):
        raise ValueError(
            "L'horizon doit être un entier entre 1 et 4."
        )

    tracking_uri = configure_tracking()

    manifest = get_active_model()

    champion = manifest["champion"]

    client = MlflowClient()

    registered_version = client.get_model_version_by_alias(
        champion["registered_name"],
        "champion"
    )

    if (
        str(registered_version.version)
        != str(champion["version"])
        or registered_version.run_id != champion["run_id"]
    ):
        raise RuntimeError(
            "Incohérence entre le manifeste et MLflow."
        )

    model = load_model(
        tracking_uri,
        champion["version_uri"]
    )

    forecasts = model.predict(
        pd.DataFrame({"horizon": [int(horizon)]})
    )

    if (
        len(forecasts) != horizon
        or forecasts["horizon"].tolist()
            != list(range(1, horizon + 1))
        or not np.isfinite(forecasts["prediction"]).all()
        or not forecasts["prediction"].gt(0).all()
    ):
        raise RuntimeError("Prévisions non valides.")

    return {
        "status": "success",
        "model": champion["family"],
        "version": champion["version"],
        "run_id": champion["run_id"],
        "training_end": manifest["training_end"],
        "horizon": int(horizon),

        "predictions": [
            {
                "period": str(row.period),
                "horizon": int(row.horizon),
                "prediction": float(row.prediction)
            }
            for row in forecasts.itertuples(index=False)
        ]
    }
