"""Calcul des erreurs de prévision lorsque les valeurs réelles arrivent (Membre 3).

Fonctions pures, sans dépendance à la base ou à l'API.
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Iterable, Mapping


def forecast_error(predicted: float, actual: float) -> dict:
    """Erreur signée (réel - prévu) et erreur absolue en pourcentage."""
    if actual is None or not math.isfinite(actual) or actual <= 0:
        raise ValueError("La valeur réelle doit être un nombre strictement positif.")
    if predicted is None or not math.isfinite(predicted):
        raise ValueError("La prévision doit être un nombre fini.")
    error = float(actual) - float(predicted)
    return {"error": error, "ape": abs(error) / float(actual) * 100.0}


def classify_ape(ape: float, warning: float = 5.0, critical: float = 10.0) -> str | None:
    """Niveau d'alerte associé à une APE : None, 'warning' ou 'critical'."""
    if ape >= critical:
        return "critical"
    if ape >= warning:
        return "warning"
    return None


def summarize(errors: Iterable[Mapping]) -> dict:
    """MAE, RMSE, MAPE globaux et par horizon à partir de dicts {horizon, error, ape}."""
    rows = list(errors)
    if not rows:
        return {"n": 0, "MAE": None, "RMSE": None, "MAPE": None, "by_horizon": []}

    def _stats(items: list[Mapping]) -> dict:
        n = len(items)
        return {
            "n": n,
            "MAE": sum(abs(r["error"]) for r in items) / n,
            "RMSE": math.sqrt(sum(r["error"] ** 2 for r in items) / n),
            "MAPE": sum(r["ape"] for r in items) / n,
        }

    groups: dict[int, list[Mapping]] = defaultdict(list)
    for r in rows:
        groups[int(r["horizon"])].append(r)

    return {
        **_stats(rows),
        "by_horizon": [{"horizon": h, **_stats(groups[h])} for h in sorted(groups)],
    }
