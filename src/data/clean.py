"""Étape 02 — Nettoyage et standardisation des données ANRT.

Règles appliquées (voir docs/data_dictionary.md) :
  1. Périodes « T1-2006 » -> « 2006Q1 » + date de fin de trimestre.
  2. Unités : toutes les séries de parc sont converties en ABONNEMENTS (entiers).
     Les séries en milliers sont multipliées par 1000 ; la FTTH est déjà en abonnés.
     Le taux de pénétration (ratio) est converti en pourcentage.
  3. Valeurs manquantes :
     - « structurelles » (la série / l'offre n'existait pas encore, ex. Orange ADSL
       avant 2018, mobile avant 2007, FTTH avant T4-2015) -> 0 abonnement ;
     - « non mesurées » (décomposition data-only / voix+data avant 2011,
       taux de pénétration avant T4-2010) -> laissées à NaN (pas de valeur inventée).
  4. Rupture méthodologique FTTH : avant 2019, l'ANRT inclut la FTTH dans
     « autres offres ». On crée `other_offers_excl_ftth` pour avoir une série homogène.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.data.ingest import SERIES

# Séries de parc dont un NaN signifie « pas encore d'abonnés » -> 0
STRUCTURAL_ZERO_COLS = [
    "adsl_iam", "adsl_orange", "adsl_inwi",
    "mobile_iam", "mobile_orange", "mobile_inwi", "mobile_total",
    "ftth_total",
    "internet_iam", "internet_orange", "internet_inwi",
]
# Séries non mesurées par l'ANRT sur le début de la période -> NaN conservé
NOT_MEASURED_COLS = ["mobile_data_only", "mobile_voice_data", "penetration_rate"]

FTTH_SEPARATE_FROM_YEAR = 2019

# Ordre final des colonnes du CSV livré au Membre 2
OUTPUT_COLUMNS = [
    "period", "period_end", "year", "quarter",
    "total_internet",
    "adsl_total", "mobile_total", "ftth_total", "leased_lines", "other_offers",
    "other_offers_excl_ftth",
    "internet_iam", "internet_orange", "internet_inwi",
    "adsl_iam", "adsl_orange", "adsl_inwi",
    "mobile_iam", "mobile_orange", "mobile_inwi",
    "mobile_data_only", "mobile_voice_data",
    "penetration_rate_pct",
]


def standardize_periods(df: pd.DataFrame) -> pd.DataFrame:
    """Convertit 'T1-2006' en Period trimestriel (2006Q1) + date de fin de trimestre."""
    out = df.copy()
    parts = out["period_raw"].str.extract(r"^T(?P<q>[1-4])-(?P<y>\d{4})$").astype(int)
    out["period"] = pd.PeriodIndex.from_fields(year=parts["y"], quarter=parts["q"], freq="Q")
    out["period_end"] = out["period"].dt.end_time.dt.normalize()
    out["year"] = parts["y"].to_numpy()
    out["quarter"] = parts["q"].to_numpy()
    return out.drop(columns="period_raw")


def fill_missing(df: pd.DataFrame) -> pd.DataFrame:
    """NaN structurels -> 0 ; NaN « non mesurés » conservés."""
    out = df.copy()
    out[STRUCTURAL_ZERO_COLS] = out[STRUCTURAL_ZERO_COLS].fillna(0)
    return out


def convert_units(df: pd.DataFrame) -> pd.DataFrame:
    """Milliers -> abonnements entiers ; ratio -> pourcentage."""
    out = df.copy()
    for name, unit in SERIES.values():
        if unit == "milliers":
            out[name] = (out[name] * 1000).round()
        elif unit == "unités":
            out[name] = out[name].round()
    out["penetration_rate_pct"] = (out.pop("penetration_rate") * 100).round(2)
    count_cols = [n for n, u in SERIES.values() if u in ("milliers", "unités")]
    out[count_cols] = out[count_cols].astype("Int64")  # entier nullable (garde les NaN)
    return out


def harmonize_ftth(df: pd.DataFrame) -> pd.DataFrame:
    """Série « autres offres » hors FTTH, homogène sur toute la période."""
    out = df.copy()
    before = out["year"] < FTTH_SEPARATE_FROM_YEAR
    excl = out["other_offers"].astype("float") - np.where(before, out["ftth_total"].astype("float"), 0)
    out["other_offers_excl_ftth"] = excl.clip(lower=0).round().astype("Int64")
    return out


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    """Pipeline complet de nettoyage : données brutes -> dataset propre."""
    df = standardize_periods(raw)
    df = fill_missing(df)
    df = convert_units(df)
    df = harmonize_ftth(df)
    df = df.rename(columns={"internet_total": "total_internet"})
    df = df.sort_values("period").drop_duplicates(subset="period", keep="last")
    return df[OUTPUT_COLUMNS].reset_index(drop=True)


def to_csv_ready(df: pd.DataFrame) -> pd.DataFrame:
    """Période en texte « 2006Q1 » et date ISO pour un CSV portable."""
    out = df.copy()
    out["period"] = out["period"].astype(str)
    out["period_end"] = out["period_end"].dt.strftime("%Y-%m-%d")
    return out
