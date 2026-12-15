"""Étape 01 — Ingestion du fichier ANRT parc_internet.xlsx.

Structure du fichier source (feuille « Parc_Internet ») :
  - lignes 0–17 : légende des séries (code A..R -> libellé + unité)
  - ligne 19    : en-tête « Période (à fin) | A | B | ... | R »
  - lignes 20+  : une ligne par trimestre, format « T1-2006 »

`load_raw()` renvoie les données brutes avec des noms de colonnes explicites,
SANS aucune transformation de valeur (les conversions d'unités sont faites
à l'étape 02, nettoyage).
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

RAW_PATH = Path("data/raw/parc_internet.xlsx")
SHEET_NAME = "Parc_Internet"

# Code ANRT -> (nom de colonne, unité dans le fichier source)
SERIES: dict[str, tuple[str, str]] = {
    "A": ("adsl_iam", "milliers"),
    "B": ("adsl_orange", "milliers"),        # MEDI TELECOM (Orange Maroc)
    "C": ("adsl_inwi", "milliers"),          # WANA CORPORATE (inwi)
    "D": ("adsl_total", "milliers"),
    "E": ("mobile_iam", "milliers"),
    "F": ("mobile_orange", "milliers"),
    "G": ("mobile_inwi", "milliers"),
    "H": ("mobile_total", "milliers"),
    "I": ("mobile_data_only", "milliers"),
    "J": ("mobile_voice_data", "milliers"),
    "K": ("ftth_total", "unités"),           # seule série en abonnés, pas en milliers
    "L": ("leased_lines", "milliers"),
    "M": ("other_offers", "milliers"),
    "N": ("internet_iam", "milliers"),
    "O": ("internet_orange", "milliers"),
    "P": ("internet_inwi", "milliers"),
    "Q": ("internet_total", "milliers"),
    "R": ("penetration_rate", "ratio"),      # 1.0 = 100 % de la population
}

PERIOD_PATTERN = re.compile(r"^T([1-4])-(\d{4})$")


def _find_header_row(raw: pd.DataFrame) -> int:
    """Repère la ligne d'en-tête (première cellule commençant par « Période »)."""
    first_col = raw.iloc[:, 0].astype(str).str.strip()
    hits = first_col[first_col.str.startswith("Période")]
    if hits.empty:
        raise ValueError("Ligne d'en-tête « Période » introuvable dans le fichier.")
    return int(hits.index[0])


def read_legend(path: str | Path = RAW_PATH) -> pd.DataFrame:
    """Lit la légende (code -> libellé ANRT) en haut de la feuille."""
    raw = pd.read_excel(path, sheet_name=SHEET_NAME, header=None, engine="openpyxl")
    header_row = _find_header_row(raw)
    legend = raw.iloc[:header_row, :2].dropna(how="all")
    legend.columns = ["code", "label"]
    legend["label"] = legend["label"].astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
    legend["column"] = legend["code"].map(lambda c: SERIES[c][0])
    legend["unit_source"] = legend["code"].map(lambda c: SERIES[c][1])
    return legend.reset_index(drop=True)


def load_raw(path: str | Path = RAW_PATH) -> pd.DataFrame:
    """Charge les données trimestrielles brutes avec des noms de colonnes explicites."""
    raw = pd.read_excel(path, sheet_name=SHEET_NAME, header=None, engine="openpyxl")
    header_row = _find_header_row(raw)

    header = raw.iloc[header_row].astype(str).str.strip().tolist()
    data = raw.iloc[header_row + 1:].copy()
    data.columns = ["period_raw"] + header[1:]
    data = data.dropna(how="all")

    unknown = set(data.columns[1:]) - set(SERIES)
    if unknown:
        raise ValueError(f"Codes de séries inattendus : {sorted(unknown)}")

    data = data.rename(columns={code: name for code, (name, _) in SERIES.items()})
    data["period_raw"] = data["period_raw"].astype(str).str.strip()

    bad = data.loc[~data["period_raw"].str.match(PERIOD_PATTERN), "period_raw"]
    if not bad.empty:
        raise ValueError(f"Périodes au format inattendu : {bad.tolist()}")

    value_cols = [name for name, _ in SERIES.values()]
    data[value_cols] = data[value_cols].apply(pd.to_numeric, errors="coerce")
    return data.reset_index(drop=True)


if __name__ == "__main__":
    df = load_raw()
    print(df.shape)
    print(df.head())
    print(df.tail())
