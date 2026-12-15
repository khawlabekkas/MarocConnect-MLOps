
import math


PROMOTION_POLICY = {
    "selection_metric": "MAPE",
    "min_relative_improvement_pct": 5.0,
    "require_rmse_improvement": True,
    "require_common_validation": True,
    "require_valid_predictions": True,
    "require_registry": True,
    "require_traceability": True,
    "test_used_for_selection": False
}


def evaluate_promotion(
    champion_metrics,
    challenger_metrics,
    common_validation,
    valid_predictions,
    registry_available,
    traceability_valid,
    policy=None
):

    policy = policy or PROMOTION_POLICY

    champion_mape = float(champion_metrics["MAPE"])
    challenger_mape = float(challenger_metrics["MAPE"])

    champion_rmse = float(champion_metrics["RMSE"])
    challenger_rmse = float(challenger_metrics["RMSE"])

    values = [
        champion_mape,
        challenger_mape,
        champion_rmse,
        challenger_rmse
    ]

    if not all(math.isfinite(v) for v in values):
        raise ValueError("Métriques non finies.")

    if champion_mape <= 0 or any(v < 0 for v in values):
        raise ValueError("Métriques invalides.")

    improvement_pct = (
        (champion_mape - challenger_mape)
        / champion_mape
        * 100
    )

    checks = {
        "mape_improvement": (
            improvement_pct
            >= policy["min_relative_improvement_pct"]
        ),

        "rmse_not_degraded": (
            challenger_rmse <= champion_rmse
        ),

        "common_validation": bool(common_validation),

        "valid_predictions": bool(valid_predictions),

        "registry_available": bool(registry_available),

        "traceability_valid": bool(traceability_valid)
    }

    approved = all(checks.values())

    return {
        "approved": approved,
        "decision": (
            "PROMOTE_CHALLENGER"
            if approved
            else "KEEP_CHAMPION"
        ),
        "champion_mape": champion_mape,
        "challenger_mape": challenger_mape,
        "relative_improvement_pct": improvement_pct,
        "checks": checks,
        "failed_checks": [
            name
            for name, passed in checks.items()
            if not passed
        ]
    }
