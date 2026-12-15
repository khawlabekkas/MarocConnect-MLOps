
import numpy as np
import pandas as pd
import pytest

from src.models.registry import MarocConnectModel
from src.features.temporal import TARGET


@pytest.fixture
def history():

    return pd.DataFrame({
        "period": pd.period_range(
            "2024Q1", periods=8, freq="Q"
        ),
        TARGET: np.arange(8) * 100000 + 40000000
    })


@pytest.fixture
def model(history):

    state = {
        "family": "Naive",
        "last_value": float(history[TARGET].iloc[-1])
    }

    return MarocConnectModel(state, history)


@pytest.mark.parametrize("horizon", [1, 2, 3, 4])
def test_valid_horizons(model, horizon):

    result = model.predict(
        None,
        pd.DataFrame({"horizon": [horizon]})
    )

    assert len(result) == horizon

    assert result["horizon"].tolist() == list(
        range(1, horizon + 1)
    )


@pytest.mark.parametrize(
    "horizon", [0, -1, 5, 10, 1.5, None, "abc", True]
)
def test_invalid_horizons(model, horizon):

    with pytest.raises(ValueError):

        model.predict(
            None,
            pd.DataFrame({"horizon": [horizon]})
        )


def test_output_columns(model):

    result = model.forecast(4)

    assert result.columns.tolist() == [
        "model",
        "period",
        "horizon",
        "prediction"
    ]


def test_future_periods(model):

    result = model.forecast(4)

    assert result["period"].tolist() == [
        "2026Q1",
        "2026Q2",
        "2026Q3",
        "2026Q4"
    ]


def test_positive_predictions(model):

    result = model.forecast(4)

    assert result["prediction"].gt(0).all()
    assert np.isfinite(result["prediction"]).all()


def test_missing_horizon(model):

    with pytest.raises(ValueError):

        model.predict(
            None,
            pd.DataFrame({"other": [4]})
        )


def test_multiple_requests(model):

    with pytest.raises(ValueError):

        model.predict(
            None,
            pd.DataFrame({"horizon": [1, 2]})
        )


def test_empty_request(model):

    with pytest.raises(ValueError):

        model.predict(
            None,
            pd.DataFrame({"horizon": []})
        )


def test_reproducibility(model):

    first = model.forecast(4)
    second = model.forecast(4)

    pd.testing.assert_frame_equal(first, second)


def test_history_unchanged(model):

    original = model.history.copy(deep=True)

    model.forecast(4)

    pd.testing.assert_frame_equal(
        original,
        model.history
    )


def test_naive_predictions(model, history):

    result = model.forecast(4)

    expected = history[TARGET].iloc[-1]

    assert np.allclose(
        result["prediction"],
        expected
    )


def test_seasonal_naive(history):

    state = {
        "family": "Seasonal_Naive",
        "seasonal_values": history[TARGET].iloc[-4:].to_numpy()
    }

    model = MarocConnectModel(state, history)

    result = model.forecast(4)

    assert np.allclose(
        result["prediction"],
        state["seasonal_values"]
    )
