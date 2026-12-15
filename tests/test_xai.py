
import json
import numpy as np
import pandas as pd
import pytest

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
XAI_DIR = ROOT / "reports" / "ml" / "xai"


@pytest.fixture
def summary():
    return json.loads(
        (XAI_DIR / "xai_summary.json").read_text(
            encoding="utf-8"
        )
    )


@pytest.fixture
def model_card():
    return json.loads(
        (XAI_DIR / "model_card.json").read_text(
            encoding="utf-8"
        )
    )


@pytest.mark.parametrize("filename", [
    "shap_global_importance.csv",
    "shap_local_explanation.csv",
    "lime_local_explanation.csv",
    "shap_lime_comparison.csv",
    "xai_summary.json",
    "model_card.json",
    "model_card.md"
])
def test_exported_files(filename):
    path = XAI_DIR / filename

    assert path.exists()
    assert path.stat().st_size > 0


def test_shap_global_importance():
    df = pd.read_csv(
        XAI_DIR / "shap_global_importance.csv"
    )

    assert len(df) == 12
    assert df["feature"].is_unique
    assert df["importance_pct"].ge(0).all()
    assert np.isclose(
        df["importance_pct"].sum(), 100
    )


def test_shap_additivity(summary):
    df = pd.read_csv(
        XAI_DIR / "shap_local_explanation.csv"
    )

    reconstructed = (
        summary["shap_base_value"]
        + df["shap_value"].sum()
    )

    assert np.isclose(
        reconstructed,
        summary["prediction"],
        rtol=1e-6,
        atol=0.01
    )


def test_lime_fidelity(summary):
    assert np.isfinite(summary["lime_local_r2"])
    assert summary["lime_local_r2"] <= 1

    expected_error = abs(
        summary["prediction"]
        - summary["lime_local_prediction"]
    )

    assert np.isclose(
        expected_error,
        summary["lime_absolute_error"]
    )


def test_lime_features():
    df = pd.read_csv(
        XAI_DIR / "lime_local_explanation.csv"
    )

    assert len(df) == 12
    assert df["feature"].is_unique
    assert np.isfinite(df["lime_weight"]).all()


def test_comparison():
    df = pd.read_csv(
        XAI_DIR / "shap_lime_comparison.csv"
    )

    assert len(df) == 12

    assert np.isclose(
        df["SHAP_pct"].sum(), 100
    )

    assert np.isclose(
        df["LIME_pct"].sum(), 100
    )


def test_agreement(summary):
    assert -1 <= summary["spearman_correlation"] <= 1
    assert 0 <= summary["top5_agreement_pct"] <= 100

    assert np.isclose(
        summary["top5_agreement_pct"],
        len(summary["common_top5_features"]) / 5 * 100
    )


def test_model_traceability(summary, model_card):
    details = model_card["model_details"]

    assert details["version"] == summary["model_version"]
    assert details["run_id"] == summary["run_id"]


def test_model_card_evaluation(model_card):
    evaluation = model_card["evaluation"]

    assert evaluation["test_used_for_selection"] is False
    assert evaluation["selection_metric"] == "MAPE"

    for dataset in ["validation", "test"]:
        for metric in ["MAE", "RMSE", "MAPE", "R2"]:
            assert np.isfinite(
                evaluation[dataset][metric]
            )


def test_model_card_limitations(model_card):
    assert len(model_card["limitations"]) > 0
    assert len(model_card["intended_use"]) > 0
