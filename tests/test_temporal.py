
import numpy as np
import pandas as pd
import pytest

from src.features.temporal import (
    build_features,
    build_next_features,
    FEATURES,
    TARGET
)


@pytest.fixture
def history():
    return pd.DataFrame({
        "period": pd.period_range(
            "2020Q1", periods=12, freq="Q"
        ),
        TARGET: np.arange(100, 220, 10, dtype=float)
    })


def test_feature_columns(history):
    result = build_features(history)
    assert all(col in result.columns for col in FEATURES)


def test_feature_dimensions(history):
    result = build_features(history)
    assert len(result) == len(history) - 5
    assert len(FEATURES) == 12


def test_no_missing_features(history):
    result = build_features(history)
    assert not result[FEATURES].isna().any().any()


def test_lag_features(history):
    result = build_features(history, drop_missing=False)

    assert result.iloc[-1]["lag_1"] == 200
    assert result.iloc[-1]["lag_2"] == 190
    assert result.iloc[-1]["lag_4"] == 170


def test_rolling_means(history):
    result = build_features(history, drop_missing=False)

    assert result.iloc[-1]["rolling_mean_2"] == 195
    assert result.iloc[-1]["rolling_mean_4"] == 185


def test_next_period(history):
    period, X = build_next_features(history)

    assert period == history["period"].iloc[-1] + 1
    assert X.shape == (1, 12)


def test_training_inference_consistency(history):
    reference = build_features(history)

    period, X = build_next_features(history.iloc[:-1])

    expected = reference.loc[
        reference["period"] == period,
        FEATURES
    ].reset_index(drop=True)

    pd.testing.assert_frame_equal(
        X,
        expected,
        check_dtype=False,
        rtol=1e-9,
        atol=1e-9
    )


def test_no_target_leakage(history):
    original = build_features(history)

    modified = history.copy()
    modified.loc[modified.index[-1], TARGET] = 999999

    result = build_features(modified)

    pd.testing.assert_frame_equal(
        original[FEATURES],
        result[FEATURES]
    )


def test_duplicate_period(history):
    invalid = pd.concat(
        [history, history.iloc[[0]]],
        ignore_index=True
    )

    with pytest.raises(ValueError):
        build_features(invalid)


def test_missing_period(history):
    invalid = history.drop(index=5)

    with pytest.raises(ValueError):
        build_features(invalid)


def test_invalid_target(history):
    invalid = history.copy()
    invalid.loc[0, TARGET] = -100

    with pytest.raises(ValueError):
        build_features(invalid)


def test_insufficient_history(history):
    with pytest.raises(ValueError):
        build_next_features(history.iloc[:4])
