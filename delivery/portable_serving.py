
import json
from pathlib import Path
from functools import lru_cache
from numbers import Integral

import mlflow
import pandas as pd
import numpy as np

DELIVERY_DIR = Path(__file__).resolve().parent


def get_delivery_manifest():

    path = DELIVERY_DIR / "delivery_manifest.json"

    return json.loads(
        path.read_text(encoding="utf-8")
    )


@lru_cache(maxsize=2)
def load_portable_model(relative_path):

    model_path = DELIVERY_DIR / relative_path

    return mlflow.pyfunc.load_model(str(model_path))


def predict(horizon=4):

    if (
        isinstance(horizon, bool)
        or not isinstance(horizon, Integral)
        or not 1 <= horizon <= 4
    ):
        raise ValueError(
            "L'horizon doit être un entier entre 1 et 4."
        )

    horizon = int(horizon)

    manifest = get_delivery_manifest()

    champion = manifest["champion"]

    entry = next(
        model for model in manifest["models"]
        if model["family"] == champion["family"]
        and model["version"] == champion["version"]
    )

    model = load_portable_model(entry["relative_path"])

    predictions = model.predict(
        pd.DataFrame({"horizon": [horizon]})
    )

    if len(predictions) != horizon:
        raise RuntimeError("Nombre de prévisions incorrect.")

    values = predictions["prediction"].to_numpy()

    if not np.isfinite(values).all() or (values <= 0).any():
        raise RuntimeError("Prévisions invalides.")

    return {
        "status": "success",
        "model": champion["family"],
        "version": champion["version"],
        "run_id": champion["run_id"],
        "training_end": manifest["training_end"],
        "horizon": horizon,
        "predictions": predictions[
            ["period", "horizon", "prediction"]
        ].to_dict(orient="records")
    }
