
"""Évaluation temporelle des modèles — MarocConnect."""

import numpy as np
import pandas as pd

from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    mean_absolute_percentage_error,
    r2_score
)

from src.features.temporal import (
    build_features,
    FEATURES,
    TARGET
)


def make_validation_origins(
    dev_raw,
    n_splits=5,
    val_size=8,
    max_horizon=4
):
    """Construction des origines de validation temporelle."""

    train_df = build_features(dev_raw)

    tscv = TimeSeriesSplit(
        n_splits=n_splits,
        test_size=val_size
    )

    origins = []

    for fold, (_, val_idx) in enumerate(
        tscv.split(train_df[FEATURES]),
        start=1
    ):
        periods = train_df.iloc[val_idx]["period"].tolist()

        for offset in range(len(periods) - max_horizon + 1):

            forecast_start = periods[offset]
            forecast_end = forecast_start + max_horizon - 1

            origins.append({
                "fold": fold,
                "origin": forecast_start - 1,
                "forecast_start": forecast_start,
                "forecast_end": forecast_end
            })

    return pd.DataFrame(origins)


def evaluate_model(
    model_name,
    forecast_function,
    dev_raw,
    origins,
    max_horizon=4
):
    """Évaluation Rolling-Origin sans fuite temporelle."""

    data = dev_raw.copy()

    data["period"] = pd.PeriodIndex(
        data["period"], freq="Q"
    )

    data = data.sort_values("period")

    results = []

    for row in origins.itertuples(index=False):

        history = data[
            data["period"] <= row.origin
        ].copy()

        predictions = forecast_function(
            history,
            horizon=max_horizon
        )

        actual = data[
            data["period"].between(
                row.forecast_start,
                row.forecast_end
            )
        ][["period", TARGET]].rename(
            columns={TARGET: "actual"}
        )

        merged = predictions.merge(
            actual,
            on="period",
            how="inner",
            validate="one_to_one"
        )

        assert len(merged) == max_horizon
        assert merged["period"].min() > row.origin
        assert merged["period"].max() == row.forecast_end

        merged["model"] = model_name
        merged["fold"] = row.fold
        merged["origin"] = row.origin

        results.append(merged)

    results = pd.concat(results, ignore_index=True)

    results["error"] = (
        results["actual"] - results["prediction"]
    )

    results["absolute_error"] = results["error"].abs()

    results["absolute_percentage_error"] = (
        results["absolute_error"] / results["actual"] * 100
    )

    assert len(results) == len(origins) * max_horizon

    return results


def summarize_global(results):
    """Synthèse globale des performances par modèle."""

    summaries = []

    for model_name, group in results.groupby("model"):

        metrics = calculate_metrics(
            group["actual"],
            group["prediction"]
        )

        summaries.append({
            "model": model_name,
            "n_predictions": len(group),
            **metrics
        })

    summary = pd.DataFrame(summaries)

    summary = summary.sort_values(
        "MAPE"
    ).reset_index(drop=True)

    summary.insert(
        0, "rank", np.arange(1, len(summary) + 1)
    )

    return summary


def calculate_metrics(y_true, y_pred):
    """Calcule les métriques de performance."""

    y_true = np.asarray(y_true, dtype=float).ravel()
    y_pred = np.asarray(y_pred, dtype=float).ravel()

    if len(y_true) != len(y_pred):
        raise ValueError("Dimensions incompatibles.")

    if len(y_true) == 0:
        raise ValueError("Aucune prédiction à évaluer.")

    if not np.isfinite(y_true).all():
        raise ValueError("Valeurs réelles invalides.")

    if not np.isfinite(y_pred).all():
        raise ValueError("Prédictions invalides.")

    if np.any(y_true <= 0):
        raise ValueError("Cible incompatible avec la MAPE.")

    return {
        "MAE": float(mean_absolute_error(y_true, y_pred)),
        "RMSE": float(
            np.sqrt(mean_squared_error(y_true, y_pred))
        ),
        "MAPE": float(
            mean_absolute_percentage_error(y_true, y_pred) * 100
        ),
        "R2": float(r2_score(y_true, y_pred))
        if len(y_true) >= 2 and np.var(y_true) > 0
        else np.nan
    }


def summarize_by_horizon(results):

    summaries = []

    for (model, horizon), group in results.groupby(
        ["model", "horizon"]
    ):

        metrics = calculate_metrics(
            group["actual"],
            group["prediction"]
        )

        summaries.append({
            "model": model,
            "horizon": horizon,
            "n_predictions": len(group),
            **metrics
        })

    return pd.DataFrame(summaries)
