
import numpy as np
import pandas as pd
import mlflow.pyfunc

from src.features.temporal import TARGET
from src.models.forecasting import recursive_forecast
from src.models.optimization import recursive_growth_forecast


class MarocConnectModel(mlflow.pyfunc.PythonModel):

    def __init__(self, state, history):

        self.state = state
        self.family = state["family"]

        self.history = history[
            ["period", TARGET]
        ].copy()

        self.history["period"] = pd.PeriodIndex(
            self.history["period"],
            freq="Q"
        )

        self.history = (
            self.history
            .sort_values("period")
            .reset_index(drop=True)
        )

    def forecast(self, horizon=4):

        if horizon not in [1, 2, 3, 4]:
            raise ValueError(
                "L'horizon doit être compris entre 1 et 4."
            )

        last_period = self.history["period"].iloc[-1]

        if self.family == "Naive":

            values = [
                self.state["last_value"]
            ] * horizon

        elif self.family == "Seasonal_Naive":

            values = [
                self.state["seasonal_values"][i % 4]
                for i in range(horizon)
            ]

        elif self.family == "Holt_Winters":

            values = (
                np.asarray(
                    self.state["model"].forecast(horizon)
                ) * self.state["scale"]
            )

        elif self.family == "Ridge":

            results = recursive_forecast(
                self.state["model"],
                self.history,
                horizon=horizon
            )

            values = results["prediction"].to_numpy()

        elif self.family in ["Random_Forest", "XGBoost"]:

            results = recursive_growth_forecast(
                self.state["model"],
                self.history,
                horizon=horizon
            )

            values = results["prediction"].to_numpy()

        else:

            raise ValueError(
                f"Modèle non supporté : {self.family}"
            )

        values = np.asarray(values, dtype=float)

        if not np.isfinite(values).all():
            raise ValueError("Prévisions non valides.")

        values = np.maximum(values, 1.0)

        return pd.DataFrame({
            "model": self.family,
            "period": [
                str(last_period + h)
                for h in range(1, horizon + 1)
            ],
            "horizon": list(range(1, horizon + 1)),
            "prediction": values
        })

    def predict(self, context, model_input, params=None):

        if "horizon" not in model_input.columns:
            raise ValueError("Colonne horizon manquante.")

        if len(model_input) != 1:
            raise ValueError("Une seule requête est attendue.")

        horizon = model_input["horizon"].iloc[0]

        if isinstance(horizon, (bool, np.bool_)):
            raise ValueError("Horizon non valide.")

        if horizon not in [1, 2, 3, 4]:
            raise ValueError("Horizon non valide.")

        return self.forecast(int(horizon))
