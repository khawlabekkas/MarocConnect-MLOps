
"""Tests unitaires des modèles MarocConnect."""

import numpy as np
import pandas as pd
import pytest

from src.features.temporal import TARGET

from src.models.forecasting import (
    naive_forecast,
    seasonal_naive_forecast,
    holt_winters_forecast,
    ridge_forecast,
    random_forest_forecast,
    xgboost_forecast
)

from src.models.evaluation import (
    calculate_metrics,
    make_validation_origins,
    evaluate_model
)


@pytest.fixture
def history():
    n = 60
    t = np.arange(n)

    return pd.DataFrame({
        "period": pd.period_range(
            "2006Q1", periods=n, freq="Q"
        ),
        TARGET: (
            1000000
            + 50000 * t
            + 30000 * np.sin(2 * np.pi * t / 4)
        )
    })


MODELS = [
    naive_forecast,
    seasonal_naive_forecast,
    holt_winters_forecast,
    ridge_forecast,
    random_forest_forecast,
    xgboost_forecast
]


@pytest.mark.parametrize("model", MODELS)
@pytest.mark.parametrize("horizon", [1, 2, 3, 4])
def test_forecast_validity(model, horizon, history):

    original = history.copy(deep=True)

    predictions = model(
        history,
        horizon=horizon
    )

    assert len(predictions) == horizon

    assert list(predictions["horizon"]) == list(
        range(1, horizon + 1)
    )

    expected_periods = pd.period_range(
        history["period"].iloc[-1] + 1,
        periods=horizon,
        freq="Q"
    )

    assert list(predictions["period"]) == list(
        expected_periods
    )

    assert np.isfinite(
        predictions["prediction"]
    ).all()

    assert predictions["prediction"].gt(0).all()

    pd.testing.assert_frame_equal(history, original)


def test_naive_values(history):

    predictions = naive_forecast(history, horizon=4)

    expected = history[TARGET].iloc[-1]

    assert np.allclose(
        predictions["prediction"],
        expected
    )


def test_seasonal_naive_values(history):

    predictions = seasonal_naive_forecast(
        history, horizon=4
    )

    expected = history[TARGET].iloc[-4:].to_numpy()

    assert np.allclose(
        predictions["prediction"],
        expected
    )


@pytest.mark.parametrize("model", MODELS)
def test_invalid_horizon(model, history):

    with pytest.raises(ValueError):
        model(history, horizon=0)


def test_perfect_metrics():

    actual = [100, 200, 300]

    metrics = calculate_metrics(actual, actual)

    assert metrics["MAE"] == pytest.approx(0)
    assert metrics["RMSE"] == pytest.approx(0)
    assert metrics["MAPE"] == pytest.approx(0)
    assert metrics["R2"] == pytest.approx(1)


def test_validation_origins(history):

    origins = make_validation_origins(
        history,
        n_splits=3,
        val_size=8,
        max_horizon=4
    )

    assert len(origins) == 15

    assert (
        origins["forecast_start"] > origins["origin"]
    ).all()

    assert (
        origins["forecast_end"] <= history["period"].max()
    ).all()


def test_rolling_origin_evaluation(history):

    origins = make_validation_origins(
        history,
        n_splits=3,
        val_size=8,
        max_horizon=4
    )

    results = evaluate_model(
        model_name="Naive",
        forecast_function=naive_forecast,
        dev_raw=history,
        origins=origins,
        max_horizon=4
    )

    assert len(results) == 60

    assert (
        results["period"] > results["origin"]
    ).all()

    assert results["prediction"].gt(0).all()

    assert results.groupby("horizon").size().eq(15).all()
