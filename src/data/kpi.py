"""Étape 03 — Analyse du marché : KPI, croissances, parts de marché.

Fonctions statistiques réutilisables (le Membre 3 peut les appeler depuis l'API).
Toutes prennent le dataset propre (sortie de `clean`, ou internet_clean.csv relu).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

OPERATORS = {"internet_iam": "Maroc Telecom", "internet_orange": "Orange", "internet_inwi": "inwi"}
TECHNOLOGIES = {
    "mobile_total": "Mobile", "adsl_total": "ADSL", "ftth_total": "FTTH",
    "leased_lines": "Liaisons louées", "other_offers_excl_ftth": "Autres offres",
}


def _num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce").astype(float)


def qoq_growth(series: pd.Series) -> pd.Series:
    """Croissance trimestrielle en % (t vs t-1)."""
    return (_num(series).pct_change(fill_method=None) * 100).replace([np.inf, -np.inf], np.nan)


def yoy_growth(series: pd.Series) -> pd.Series:
    """Croissance annuelle glissante en % (t vs t-4 trimestres)."""
    return (_num(series).pct_change(periods=4, fill_method=None) * 100).replace([np.inf, -np.inf], np.nan)


def cagr(start_value: float, end_value: float, n_years: float) -> float:
    """Taux de croissance annuel moyen (TCAC) en %."""
    if start_value <= 0 or n_years <= 0:
        raise ValueError("start_value et n_years doivent être > 0")
    return ((end_value / start_value) ** (1 / n_years) - 1) * 100


def shares(df: pd.DataFrame, columns: dict[str, str], total_col: str = "total_internet") -> pd.DataFrame:
    """Parts (%) de chaque colonne dans le total. Renvoie un DataFrame indexé par période."""
    total = _num(df[total_col])
    out = pd.DataFrame({label: _num(df[col]) / total * 100 for col, label in columns.items()})
    out.index = df["period"].astype(str).values
    return out


def operator_shares(df: pd.DataFrame) -> pd.DataFrame:
    return shares(df, OPERATORS)


def technology_shares(df: pd.DataFrame) -> pd.DataFrame:
    return shares(df, TECHNOLOGIES)


def hhi(share_df: pd.DataFrame) -> pd.Series:
    """Indice de concentration Herfindahl-Hirschman (0–10 000) à partir de parts en %."""
    return (share_df ** 2).sum(axis=1)


def market_table(df: pd.DataFrame) -> pd.DataFrame:
    """Table trimestrielle complète des indicateurs de marché (exportée en CSV)."""
    t = pd.DataFrame({"period": df["period"].astype(str).values,
                      "total_internet": _num(df["total_internet"]).values})
    t["qoq_growth_pct"] = qoq_growth(df["total_internet"]).values
    t["yoy_growth_pct"] = yoy_growth(df["total_internet"]).values
    for col in TECHNOLOGIES:
        t[f"{col}_yoy_pct"] = yoy_growth(df[col]).values
    op = operator_shares(df).add_prefix("share_op_").add_suffix("_pct")
    tech = technology_shares(df).add_prefix("share_tech_").add_suffix("_pct")
    op.columns = [c.replace(" ", "_").lower() for c in op.columns]
    tech.columns = [c.replace(" ", "_").replace("é", "e").lower() for c in tech.columns]
    t = pd.concat([t, op.reset_index(drop=True), tech.reset_index(drop=True)], axis=1)
    t["hhi_operators"] = hhi(operator_shares(df)).values
    t["penetration_rate_pct"] = _num(df["penetration_rate_pct"]).values
    return t.round(4)


def summary_kpis(df: pd.DataFrame) -> dict:
    """KPI clés de la dernière période (pour le dashboard « Overview »)."""
    last = df.iloc[-1]
    first = df.iloc[0]
    n_years = (len(df) - 1) / 4
    op = operator_shares(df).iloc[-1]
    tech = technology_shares(df).iloc[-1]
    yoy = yoy_growth(df["total_internet"]).iloc[-1]
    qoq = qoq_growth(df["total_internet"]).iloc[-1]
    last5y = df.iloc[-21] if len(df) > 20 else first
    return {
        "last_period": str(last["period"]),
        "total_internet": int(last["total_internet"]),
        "qoq_growth_pct": round(float(qoq), 2),
        "yoy_growth_pct": round(float(yoy), 2),
        "cagr_total_pct": round(cagr(float(first["total_internet"]), float(last["total_internet"]), n_years), 2),
        "cagr_5y_pct": round(cagr(float(last5y["total_internet"]), float(last["total_internet"]), 5), 2),
        "penetration_rate_pct": None if pd.isna(last["penetration_rate_pct"]) else float(last["penetration_rate_pct"]),
        "leader_operator": op.idxmax(),
        "operator_shares_pct": {k: round(float(v), 2) for k, v in op.items()},
        "technology_shares_pct": {k: round(float(v), 2) for k, v in tech.items()},
        "hhi_operators": round(float(hhi(operator_shares(df)).iloc[-1]), 1),
        "ftth_subscribers": int(last["ftth_total"]),
        "ftth_yoy_growth_pct": round(float(yoy_growth(df["ftth_total"]).iloc[-1]), 2),
        "first_period": str(first["period"]),
        "n_quarters": int(len(df)),
    }
