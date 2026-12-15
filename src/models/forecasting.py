
"""Modèles de prévision temporelle — MarocConnect."""

import numpy as np
import pandas as pd

from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline

from statsmodels.tsa.holtwinters import ExponentialSmoothing
from xgboost import XGBRegressor

from src.features.temporal import (
    build_features,
    build_next_features,
    FEATURES,
    TARGET
)

RANDOM_STATE = 42

RIDGE_PARAMS = {'alpha': 1.0}

RF_PARAMS = {'n_estimators': 200, 'max_depth': 5, 'min_samples_split': 4, 'min_samples_leaf': 3, 'random_state': 42, 'n_jobs': -1}

XGB_PARAMS = {'n_estimators': 200, 'max_depth': 3, 'learning_rate': 0.05, 'min_child_weight': 3, 'subsample': 0.9, 'colsample_bytree': 0.9, 'reg_alpha': 0.0, 'reg_lambda': 1.0, 'objective': 'reg:squarederror', 'random_state': 42, 'n_jobs': 2, 'verbosity': 0}


def naive_forecast(history, horizon=4):
    """Prévision basée sur la dernière valeur observée."""

    if horizon not in [1, 2, 3, 4]:
        raise ValueError("Horizon invalide.")

    history = history.sort_values("period")

    last_value = float(history[TARGET].iloc[-1])
    last_period = history["period"].iloc[-1]

    predictions = []

    for h in range(1, horizon + 1):
        predictions.append({
            "period": last_period + h,
            "horizon": h,
            "prediction": max(1.0, last_value)
        })

    return pd.DataFrame(predictions)


def seasonal_naive_forecast(history, horizon=4):
    """Prévision basée sur le même trimestre précédent."""

    if horizon not in [1, 2, 3, 4]:
        raise ValueError("Horizon invalide.")

    history = history.sort_values("period")

    if len(history) < 4:
        raise ValueError("Historique saisonnier insuffisant.")

    last_period = history["period"].iloc[-1]

    seasonal_values = history[TARGET].iloc[-4:].to_numpy()

    predictions = []

    for h in range(1, horizon + 1):

        prediction = float(seasonal_values[(h - 1) % 4])

        predictions.append({
            "period": last_period + h,
            "horizon": h,
            "prediction": max(1.0, prediction)
        })

    return pd.DataFrame(predictions)


def holt_winters_forecast(history, horizon=4):
    """Prévision statistique avec Holt-Winters."""

    if horizon not in [1, 2, 3, 4]:
        raise ValueError("Horizon invalide.")

    history = history.sort_values("period")

    if len(history) < 8:
        raise ValueError("Historique insuffisant.")

    # Série temporelle trimestrielle
    series = pd.Series(
        history[TARGET].to_numpy(dtype=float),
        index=pd.PeriodIndex(
            history["period"], freq="Q"
        )
    )

    # Mise à l'échelle pour la stabilité numérique
    scale = 1_000_000

    model = ExponentialSmoothing(
        series / scale,
        trend="add",
        damped_trend=True,
        seasonal="add",
        seasonal_periods=4,
        initialization_method="estimated"
    )

    fitted_model = model.fit(optimized=True)

    forecast = np.asarray(
        fitted_model.forecast(horizon),
        dtype=float
    ) * scale

    if not np.isfinite(forecast).all():
        raise ValueError("Prédictions invalides.")

    forecast = np.maximum(forecast, 1.0)

    last_period = history["period"].iloc[-1]

    return pd.DataFrame({
        "period": [
            last_period + h
            for h in range(1, horizon + 1)
        ],
        "horizon": range(1, horizon + 1),
        "prediction": forecast
    })


def fit_ml_model(model, history):
    """Entraîne un modèle ML sur l'historique disponible."""

    features_df = build_features(history)

    X = features_df[FEATURES]
    y = features_df[TARGET]

    if len(X) == 0:
        raise ValueError("Historique insuffisant.")

    assert np.isfinite(X.to_numpy()).all()
    assert np.isfinite(y.to_numpy()).all()

    model.fit(X, y)

    return model


def recursive_forecast(model, history, horizon=4):
    """Prévision récursive sur 1 à 4 trimestres."""

    if horizon not in [1, 2, 3, 4]:
        raise ValueError("L'horizon doit être compris entre 1 et 4.")

    history = history[["period", TARGET]].copy()

    history["period"] = pd.PeriodIndex(
        history["period"], freq="Q"
    )

    history = history.sort_values("period").reset_index(drop=True)

    predictions = []

    for h in range(1, horizon + 1):

        # Construction des features du prochain trimestre
        next_period, X_next = build_next_features(history)

        # Prédiction
        prediction = float(model.predict(X_next)[0])

        if not np.isfinite(prediction):
            raise ValueError("Prédiction non finie.")

        # Contrainte métier : nombre d'abonnements positif
        prediction = max(1.0, prediction)

        predictions.append({
            "period": next_period,
            "horizon": h,
            "prediction": prediction
        })

        # Ajout de la prédiction à l'historique temporaire
        new_row = pd.DataFrame({
            "period": [next_period],
            TARGET: [prediction]
        })

        history = pd.concat(
            [history, new_row],
            ignore_index=True
        )

    return pd.DataFrame(predictions)


def ridge_forecast(history, horizon=4):

    model = Pipeline([
        ("scaler", StandardScaler()),
        ("ridge", Ridge(**RIDGE_PARAMS))
    ])

    fitted_model = fit_ml_model(
        model,
        history
    )

    return recursive_forecast(
        fitted_model,
        history,
        horizon=horizon
    )


def random_forest_forecast(history, horizon=4):

    model = RandomForestRegressor(**RF_PARAMS)

    fitted_model = fit_ml_model(
        model,
        history
    )

    return recursive_forecast(
        fitted_model,
        history,
        horizon=horizon
    )


def xgboost_forecast(history, horizon=4):

    model = XGBRegressor(**XGB_PARAMS)

    fitted_model = fit_ml_model(
        model,
        history
    )

    return recursive_forecast(
        fitted_model,
        history,
        horizon=horizon
    )
