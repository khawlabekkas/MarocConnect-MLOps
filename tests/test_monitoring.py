import math

import pytest

from src.monitoring.metrics import classify_ape, forecast_error, summarize


def test_forecast_error_sign_and_ape():
    e = forecast_error(predicted=90.0, actual=100.0)
    assert e["error"] == 10.0
    assert e["ape"] == pytest.approx(10.0)


@pytest.mark.parametrize("actual", [0, -1, math.nan, None])
def test_forecast_error_rejects_bad_actual(actual):
    with pytest.raises(ValueError):
        forecast_error(1.0, actual)


@pytest.mark.parametrize("ape,level", [(1, None), (5, "warning"), (9.9, "warning"), (10, "critical")])
def test_classify_ape(ape, level):
    assert classify_ape(ape, 5, 10) == level


def test_summarize_by_horizon():
    s = summarize(
        [
            {"horizon": 1, "error": 3.0, "ape": 3.0},
            {"horizon": 1, "error": -4.0, "ape": 4.0},
            {"horizon": 2, "error": 0.0, "ape": 0.0},
        ]
    )
    assert s["n"] == 3
    assert s["MAE"] == pytest.approx(7 / 3)
    assert s["RMSE"] == pytest.approx(math.sqrt(25 / 3))
    assert [h["horizon"] for h in s["by_horizon"]] == [1, 2]
    assert s["by_horizon"][0]["MAPE"] == pytest.approx(3.5)


def test_summarize_empty():
    assert summarize([])["n"] == 0
