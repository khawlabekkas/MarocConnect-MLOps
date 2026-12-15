
import numpy as np
import pandas as pd

from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from xgboost import XGBRegressor
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from src.features.temporal import (
    build_features,
    build_next_features,
    FEATURES,
    TARGET
)

from src.models import forecasting

GROWTH_TARGET = "target_growth"

RF_GROWTH_PARAMS = forecasting.RF_PARAMS.copy()
XGB_GROWTH_PARAMS = forecasting.XGB_PARAMS.copy()


def build_growth_training_data(history):

    features_df = build_features(history)

    growth_target = (
        history[["period", TARGET]]
        .copy()
        .sort_values("period")
    )

    growth_target["period"] = pd.PeriodIndex(
        growth_target["period"],
        freq="Q"
    )

    growth_target[GROWTH_TARGET] = (
        growth_target[TARGET].pct_change() * 100
    )

    training_data = features_df.merge(
        growth_target[["period", GROWTH_TARGET]],
        on="period",
        how="inner",
        validate="one_to_one"
    )

    training_data = training_data.dropna(
        subset=FEATURES + [GROWTH_TARGET]
    )

    X = training_data[FEATURES]
    y = training_data[GROWTH_TARGET]

    assert GROWTH_TARGET not in X.columns
    assert np.isfinite(X.to_numpy()).all()
    assert np.isfinite(y.to_numpy()).all()

    return X, y


def recursive_growth_forecast(model, history, horizon=4):

    if horizon not in [1, 2, 3, 4]:
        raise ValueError("Horizon invalide.")

    history = history[["period", TARGET]].copy()

    history["period"] = pd.PeriodIndex(
        history["period"], freq="Q"
    )

    history = history.sort_values(
        "period"
    ).reset_index(drop=True)

    predictions = []

    for h in range(1, horizon + 1):

        next_period, X_next = build_next_features(
            history
        )

        # Prédiction du taux de croissance
        predicted_growth = float(
            model.predict(X_next)[0]
        )

        if not np.isfinite(predicted_growth):
            raise ValueError("Croissance prédite invalide.")

        # Dernière valeur disponible
        last_value = float(
            history[TARGET].iloc[-1]
        )

        # Reconstruction du nombre d'abonnements
        predicted_total = last_value * (
            1 + predicted_growth / 100
        )

        if not np.isfinite(predicted_total):
            raise ValueError("Prévision invalide.")

        predicted_total = max(1.0, predicted_total)

        predictions.append({
            "period": next_period,
            "horizon": h,
            "prediction": predicted_total,
            "predicted_growth": predicted_growth
        })

        # Réinjection de la valeur prédite
        history = pd.concat(
            [
                history,
                pd.DataFrame({
                    "period": [next_period],
                    TARGET: [predicted_total]
                })
            ],
            ignore_index=True
        )

    return pd.DataFrame(predictions)


def random_forest_growth_forecast(
    history,
    horizon=4,
    params=None
):

    config = RF_GROWTH_PARAMS.copy()

    if params is not None:
        config.update(params)

    X, y = build_growth_training_data(history)

    model = RandomForestRegressor(**config)

    model.fit(X, y)

    return recursive_growth_forecast(
        model,
        history,
        horizon=horizon
    )


def xgboost_growth_forecast(
    history,
    horizon=4,
    params=None
):

    config = XGB_GROWTH_PARAMS.copy()

    if params is not None:
        config.update(params)

    X, y = build_growth_training_data(history)

    model = XGBRegressor(**config)

    model.fit(X, y)

    return recursive_growth_forecast(
        model,
        history,
        horizon=horizon
    )


def ridge_optimized_forecast(
    history,
    horizon=4,
    alpha=1.0
):

    model = Pipeline([
        ("scaler", StandardScaler()),
        ("ridge", Ridge(alpha=alpha))
    ])

    model = forecasting.fit_ml_model(
        model,
        history
    )

    return forecasting.recursive_forecast(
        model,
        history,
        horizon=horizon
    )


def holt_winters_optimized_forecast(
    history,
    horizon=4,
    trend="add",
    seasonal="add",
    damped_trend=True
):

    if horizon not in [1, 2, 3, 4]:
        raise ValueError("Horizon invalide.")

    history = history.sort_values("period").copy()

    series = pd.Series(
        history[TARGET].to_numpy(dtype=float),
        index=pd.PeriodIndex(
            history["period"],
            freq="Q"
        )
    )

    scale = 1_000_000

    model = ExponentialSmoothing(
        series / scale,
        trend=trend,
        seasonal=seasonal,
        damped_trend=damped_trend,
        seasonal_periods=4,
        initialization_method="estimated"
    ).fit(optimized=True)

    predictions = np.asarray(
        model.forecast(horizon)
    ) * scale

    if not np.isfinite(predictions).all():
        raise ValueError("Prévisions invalides.")

    last_period = series.index[-1]

    return pd.DataFrame({
        "period": [
            last_period + h
            for h in range(1, horizon + 1)
        ],
        "horizon": range(1, horizon + 1),
        "prediction": np.maximum(1.0, predictions)
    })




from functools import partial
from pathlib import Path
import yaml


def load_forecasters(params_path):

    with open(
        Path(params_path),
        "r",
        encoding="utf-8"
    ) as f:

        config = yaml.safe_load(f)

    models = config["forecasting"]["models"]

    hw_params = models["Holt_Winters"]["params"]

    return {

        "Naive": forecasting.naive_forecast,

        "Seasonal_Naive":
            forecasting.seasonal_naive_forecast,

        "Holt_Winters": partial(
            holt_winters_optimized_forecast,
            trend=hw_params["trend"],
            seasonal=hw_params["seasonal"],
            damped_trend=hw_params["damped_trend"]
        ),

        "Ridge": partial(
            ridge_optimized_forecast,
            **models["Ridge"]["params"]
        ),

        "Random_Forest": partial(
            random_forest_growth_forecast,
            params=models["Random_Forest"]["params"]
        ),

        "XGBoost": partial(
            xgboost_growth_forecast,
            params=models["XGBoost"]["params"]
        )
    }
