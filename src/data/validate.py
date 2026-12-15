"""Étape 02 — Validation du dataset nettoyé.

Chaque contrôle renvoie un résultat (nom, statut, détail). `validate()` lève
`DataValidationError` si un contrôle bloquant échoue : le pipeline s'arrête
plutôt que de livrer des données fausses au Membre 2.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import pandas as pd

# Tolérance des égalités comptables : l'ANRT arrondit chaque série au millier,
# la somme de 5 séries arrondies peut donc s'écarter de quelques milliers.
IDENTITY_TOLERANCE = 6_000  # abonnements

REQUIRED_COLUMNS = ["period", "period_end", "total_internet"]
EXPECTED_FIRST_PERIOD = pd.Period("2006Q1", freq="Q")


class DataValidationError(ValueError):
    """Le dataset ne respecte pas le contrat de données."""


@dataclass
class CheckResult:
    name: str
    passed: bool
    detail: str


def _ident(df: pd.DataFrame, total: str, parts: list[str]) -> pd.Series:
    return (df[total].astype(float) - df[parts].astype(float).sum(axis=1)).abs()


def run_checks(df: pd.DataFrame) -> list[CheckResult]:
    res: list[CheckResult] = []

    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    res.append(CheckResult("schema_colonnes_requises", not missing_cols,
                           f"manquantes : {missing_cols}" if missing_cols else "ok"))
    if missing_cols:
        return res

    periods = pd.PeriodIndex(df["period"], freq="Q")
    n_dup = int(periods.duplicated().sum())
    res.append(CheckResult("periodes_sans_doublon", n_dup == 0, f"{n_dup} doublon(s)"))

    res.append(CheckResult("ordre_chronologique", bool(periods.is_monotonic_increasing),
                           "trié" if periods.is_monotonic_increasing else "non trié"))

    expected = pd.period_range(periods.min(), periods.max(), freq="Q")
    gaps = sorted(set(expected) - set(periods))
    res.append(CheckResult("trimestres_continus", not gaps,
                           f"{len(periods)} trimestres {periods.min()}→{periods.max()}"
                           + (f", manquants : {[str(g) for g in gaps]}" if gaps else "")))

    res.append(CheckResult("debut_serie_2006Q1", periods.min() == EXPECTED_FIRST_PERIOD,
                           f"début : {periods.min()}"))

    na_target = int(df["total_internet"].isna().sum())
    res.append(CheckResult("cible_sans_manquant", na_target == 0, f"{na_target} NaN dans total_internet"))

    count_cols = [c for c in df.columns if c not in ("period", "period_end", "year", "quarter",
                                                       "penetration_rate_pct")]
    neg = {c: int((df[c].astype(float) < 0).sum()) for c in count_cols if (df[c].astype(float) < 0).any()}
    res.append(CheckResult("valeurs_non_negatives", not neg, f"négatifs : {neg}" if neg else "ok"))

    identities = {
        "adsl_total = somme opérateurs": _ident(df, "adsl_total", ["adsl_iam", "adsl_orange", "adsl_inwi"]),
        "mobile_total = somme opérateurs": _ident(df, "mobile_total", ["mobile_iam", "mobile_orange", "mobile_inwi"]),
        "total_internet = somme opérateurs": _ident(df, "total_internet",
                                                    ["internet_iam", "internet_orange", "internet_inwi"]),
        "total_internet = somme technologies": _ident(
            df, "total_internet",
            ["adsl_total", "mobile_total", "ftth_total", "leased_lines", "other_offers_excl_ftth"]),
    }
    measured = df["mobile_data_only"].notna()
    identities["mobile_total = data_only + voix_data"] = _ident(
        df[measured], "mobile_total", ["mobile_data_only", "mobile_voice_data"])
    for name, gap in identities.items():
        mx = float(gap.max()) if len(gap) else 0.0
        res.append(CheckResult(f"coherence : {name}", mx <= IDENTITY_TOLERANCE,
                               f"écart max {mx:,.0f} abonnements (tolérance {IDENTITY_TOLERANCE:,})"))

    pen = df["penetration_rate_pct"].dropna()
    ok_pen = bool(((pen > 0) & (pen < 200)).all())
    res.append(CheckResult("penetration_plausible", ok_pen, f"min {pen.min():.2f} %, max {pen.max():.2f} %"))
    return res


def validate(df: pd.DataFrame) -> list[CheckResult]:
    results = run_checks(df)
    failed = [r for r in results if not r.passed]
    if failed:
        msg = "; ".join(f"{r.name} ({r.detail})" for r in failed)
        raise DataValidationError(f"Validation échouée : {msg}")
    return results


def report(results: list[CheckResult]) -> dict:
    return {"passed": all(r.passed for r in results), "checks": [asdict(r) for r in results]}
