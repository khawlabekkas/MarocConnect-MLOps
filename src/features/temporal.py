
"""Construction des variables temporelles de MarocConnect."""

import numpy as np
import pandas as pd

TARGET = "total_internet"

FEATURES = [
    "time_idx",
    "year",
    "quarter",
    "quarter_sin",
    "quarter_cos",
    "lag_1",
    "lag_2",
    "lag_4",
    "rolling_mean_2",
    "rolling_mean_4",
    "growth_qoq",
    "growth_yoy"
]

LAGS = [1, 2, 4]

ORIGIN = pd.Period("2006Q1", freq="Q")


def build_features(df, drop_missing=True):
    """Construit les features à partir de l'historique disponible."""

    data = df[["period", TARGET]].copy()

    data["period"] = pd.PeriodIndex(
        data["period"], freq="Q"
    )

    data = data.sort_values("period").reset_index(drop=True)

    if data.empty:
        raise ValueError("Dataset vide.")

    if data["period"].isna().any():
        raise ValueError("Périodes manquantes.")

    if data["period"].duplicated().any():
        raise ValueError("Périodes dupliquées.")

    expected = pd.period_range(
        data["period"].min(),
        data["period"].max(),
        freq="Q"
    )

    if not pd.PeriodIndex(data["period"]).equals(expected):
        raise ValueError("Historique trimestriel non continu.")

    data[TARGET] = pd.to_numeric(data[TARGET], errors="raise")

    if not np.isfinite(data[TARGET]).all():
        raise ValueError("Valeurs cibles invalides.")

    if not data[TARGET].gt(0).all():
        raise ValueError("La cible doit être strictement positive.")

    # Variables temporelles
    data["period_end"] = (
        data["period"].dt.to_timestamp(how="end").dt.normalize()
    )

    data["time_idx"] = (
        data["period"].astype("int64") - ORIGIN.ordinal
    )

    data["year"] = data["period"].dt.year
    data["quarter"] = data["period"].dt.quarter

    # Encodage cyclique
    data["quarter_sin"] = np.sin(
        2 * np.pi * (data["quarter"] - 1) / 4
    )

    data["quarter_cos"] = np.cos(
        2 * np.pi * (data["quarter"] - 1) / 4
    )

    # Variables retardées
    for lag in LAGS:
        data[f"lag_{lag}"] = data[TARGET].shift(lag)

    # Moyennes mobiles historiques
    for window in [2, 4]:
        data[f"rolling_mean_{window}"] = (
            data[TARGET].shift(1).rolling(window).mean()
        )

    # Croissance historique
    data["growth_qoq"] = (
        data[TARGET].pct_change(1).shift(1) * 100
    )

    data["growth_yoy"] = (
        data[TARGET].pct_change(4).shift(1) * 100
    )

    if drop_missing:
        data = data.dropna(
            subset=FEATURES + [TARGET]
        ).reset_index(drop=True)

    return data


def build_next_features(history):
    """Construit les features du prochain trimestre."""

    data = build_features(history, drop_missing=False)

    if len(data) < 5:
        raise ValueError(
            "Au moins cinq trimestres historiques sont nécessaires."
        )

    next_period = data["period"].iloc[-1] + 1
    values = data[TARGET].to_numpy(dtype=float)

    quarter = next_period.quarter

    features = {
        "time_idx": next_period.ordinal - ORIGIN.ordinal,
        "year": next_period.year,
        "quarter": quarter,
        "quarter_sin": np.sin(2 * np.pi * (quarter - 1) / 4),
        "quarter_cos": np.cos(2 * np.pi * (quarter - 1) / 4),
        "lag_1": values[-1],
        "lag_2": values[-2],
        "lag_4": values[-4],
        "rolling_mean_2": values[-2:].mean(),
        "rolling_mean_4": values[-4:].mean(),
        "growth_qoq": (values[-1] / values[-2] - 1) * 100,
        "growth_yoy": (values[-1] / values[-5] - 1) * 100
    }

    X_next = pd.DataFrame([features], columns=FEATURES)

    if not np.isfinite(X_next.to_numpy()).all():
        raise ValueError("Features futures invalides.")

    return next_period, X_next
