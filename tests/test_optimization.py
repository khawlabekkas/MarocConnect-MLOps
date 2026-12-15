
import numpy as np
import pandas as pd
import pytest

from pathlib import Path

from src.features.temporal import FEATURES, TARGET

from src.models.optimization import (
    build_growth_training_data,
    load_forecasters
)

ROOT = Path(__file__).resolve().parents[1]

MODEL_NAMES = [
    "Naive",
    "Seasonal_Naive",
    "Holt_Winters",
    "Ridge",
    "Random_Forest",
    "XGBoost"
]


@pytest.fixture
def history():

    periods = pd.period_range(
        "2006Q1",
        periods=60,
        freq="Q"
    )

    t = np.arange(60)

    return pd.DataFrame({
        "period": periods,
        TARGET: (
            1_000_000
            + 50_000 * t
            + 30_000 * np.sin(2 * np.pi * t / 4)
        )
    })


@pytest.fixture(scope="module")
def forecasters():

    return load_forecasters(
        ROOT / "params.yaml"
    )


def test_load_six_models(forecasters):

    assert set(forecasters) == set(MODEL_NAMES)

    assert all(
        callable(f)
        for f in forecasters.values()
    )


def test_growth_training_data(history):

    X, y = build_growth_training_data(history)

    assert len(X) == len(y)
    assert list(X.columns) == FEATURES
    assert np.isfinite(X.to_numpy()).all()
    assert np.isfinite(y.to_numpy()).all()


def test_growth_target_values(history):

    X, y = build_growth_training_data(history)

    expected = (
        history[TARGET]
        .pct_change()
        .mul(100)
        .iloc[5:]
        .to_numpy()
    )

    np.testing.assert_allclose(
        y.to_numpy(),
        expected
    )


@pytest.mark.parametrize("model_name", MODEL_NAMES)
@pytest.mark.parametrize("horizon", [1, 2, 3, 4])
def test_optimized_forecast(
    history,
    forecasters,
    model_name,
    horizon
):

    original = history.copy(deep=True)

    predictions = forecasters[model_name](
        history,
        horizon=horizon
    )

    assert len(predictions) == horizon

    assert predictions["horizon"].tolist() == list(
        range(1, horizon + 1)
    )

    expected_periods = [
        history["period"].iloc[-1] + h
        for h in range(1, horizon + 1)
    ]

    assert predictions["period"].tolist() == expected_periods

    assert np.isfinite(
        predictions["prediction"]
    ).all()

    assert predictions["prediction"].gt(0).all()

    pd.testing.assert_frame_equal(
        history,
        original
    )


@pytest.mark.parametrize("model_name", MODEL_NAMES)
def test_invalid_horizon(
    history,
    forecasters,
    model_name
):

    with pytest.raises(ValueError):

        forecasters[model_name](
            history,
            horizon=5
        )
