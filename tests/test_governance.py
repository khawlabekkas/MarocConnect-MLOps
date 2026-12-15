
import json
from pathlib import Path

import numpy as np
import pytest

from src.models.governance import (
    PROMOTION_POLICY,
    evaluate_promotion
)

from src.models.serving import (
    predict,
    get_active_model
)


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports" / "ml"

CHAMPION = {
    "MAPE": 4.1842,
    "RMSE": 1173977
}

CHALLENGER = {
    "MAPE": 3.50,
    "RMSE": 1000000
}


def decide(challenger=None, **overrides):

    arguments = {
        "champion_metrics": CHAMPION,
        "challenger_metrics": (
            CHALLENGER if challenger is None
            else challenger
        ),
        "common_validation": True,
        "valid_predictions": True,
        "registry_available": True,
        "traceability_valid": True
    }

    arguments.update(overrides)

    return evaluate_promotion(**arguments)


# Politique de promotion

def test_promotion_approved():

    result = decide()

    assert result["approved"] is True
    assert result["decision"] == "PROMOTE_CHALLENGER"


def test_worse_challenger_rejected():

    result = decide({
        "MAPE": 4.68,
        "RMSE": 1342065
    })

    assert result["approved"] is False
    assert result["decision"] == "KEEP_CHAMPION"


def test_insufficient_improvement():

    result = decide({
        "MAPE": 4.10,
        "RMSE": 1100000
    })

    assert result["approved"] is False
    assert "mape_improvement" in result["failed_checks"]


def test_rmse_degradation():

    result = decide({
        "MAPE": 3.50,
        "RMSE": 1500000
    })

    assert result["approved"] is False
    assert "rmse_not_degraded" in result["failed_checks"]


@pytest.mark.parametrize("criterion", [
    "common_validation",
    "valid_predictions",
    "registry_available",
    "traceability_valid"
])
def test_operational_checks(criterion):

    result = decide(**{criterion: False})

    assert result["approved"] is False
    assert criterion in result["failed_checks"]


@pytest.mark.parametrize("invalid_mape", [
    float("nan"),
    float("inf"),
    -1
])
def test_invalid_metrics(invalid_mape):

    with pytest.raises(ValueError):

        decide({
            "MAPE": invalid_mape,
            "RMSE": 1000000
        })


def test_no_test_leakage():

    assert PROMOTION_POLICY[
        "test_used_for_selection"
    ] is False


# Manifeste du modèle actif

def test_active_manifest_exists():

    assert (REPORTS / "active_model.json").exists()


def test_active_status():

    manifest = get_active_model()

    assert manifest["status"] == "ACTIVE"


def test_active_model_metadata():

    champion = get_active_model()["champion"]

    required_fields = [
        "family",
        "registered_name",
        "version",
        "run_id",
        "model_uri",
        "version_uri"
    ]

    for field in required_fields:

        assert field in champion
        assert champion[field]


def test_selection_dataset():

    manifest = get_active_model()

    assert manifest["selection"]["dataset"] == "validation"
    assert manifest["selection"]["test_used_for_selection"] is False


def test_dataset_traceability():

    import hashlib

    data_path = (
        ROOT / "data" / "processed" / "internet_clean.csv"
    )

    actual_hash = hashlib.sha256(
        data_path.read_bytes()
    ).hexdigest()

    assert get_active_model()["dataset_sha256"] == actual_hash


# Interface de prédiction

@pytest.mark.parametrize("horizon", [1, 2, 3, 4])
def test_valid_forecast(horizon):

    result = predict(horizon)

    assert result["status"] == "success"
    assert result["horizon"] == horizon
    assert len(result["predictions"]) == horizon

    for item in result["predictions"]:

        assert np.isfinite(item["prediction"])
        assert item["prediction"] > 0


@pytest.mark.parametrize("horizon", [
    0, -1, 5, 10, 2.5, "4", None, True
])
def test_invalid_forecast_horizon(horizon):

    with pytest.raises(ValueError):

        predict(horizon)


def test_prediction_traceability():

    result = predict(1)

    champion = get_active_model()["champion"]

    assert result["run_id"] == champion["run_id"]
    assert result["version"] == champion["version"]
    assert result["model"] == champion["family"]


def test_simulation_results():

    import pandas as pd

    results = pd.read_csv(
        REPORTS / "governance" / "promotion_simulations.csv"
    )

    assert len(results) == 4

    assert results["decision"].tolist() == [
        "KEEP_CHAMPION",
        "PROMOTE_CHALLENGER",
        "KEEP_CHAMPION",
        "KEEP_CHAMPION"
    ]
