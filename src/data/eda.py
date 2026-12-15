"""Étape 01 — Fonctions d'exploration (EDA) réutilisables sur les données brutes."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src.data.ingest import SERIES

FIG_DIR = Path("reports/figures")

# Année à partir de laquelle l'ANRT compte la FTTH à part dans le total
# (avant 2019, elle est incluse dans « autres offres »).
FTTH_SEPARATE_FROM = 2019


def coverage_report(df: pd.DataFrame) -> pd.DataFrame:
    """Pour chaque série : unité, première/dernière période disponible, nb de manquants."""
    rows = []
    for name, unit in SERIES.values():
        s = df.set_index("period_raw")[name]
        valid = s.dropna()
        rows.append({
            "series": name,
            "unit_source": unit,
            "first_period": valid.index[0] if len(valid) else None,
            "last_period": valid.index[-1] if len(valid) else None,
            "n_valid": int(valid.size),
            "n_missing": int(s.isna().sum()),
            "n_non_integer": int((valid % 1 != 0).sum()) if unit == "milliers" else 0,
        })
    return pd.DataFrame(rows)


def identity_residuals(df: pd.DataFrame) -> pd.DataFrame:
    """Écarts (en milliers) des relations comptables entre séries. NaN traité comme 0."""
    f = df.fillna(0)
    year = df["period_raw"].str[-4:].astype(int)
    ftth_in_total = f["ftth_total"] / 1000 * (year >= FTTH_SEPARATE_FROM)
    res = pd.DataFrame({
        "adsl_total = somme opérateurs": f["adsl_total"] - f[["adsl_iam", "adsl_orange", "adsl_inwi"]].sum(axis=1),
        "mobile_total = somme opérateurs": f["mobile_total"] - f[["mobile_iam", "mobile_orange", "mobile_inwi"]].sum(axis=1),
        "mobile_total = data_only + voix_data": f["mobile_total"] - f[["mobile_data_only", "mobile_voice_data"]].sum(axis=1),
        "internet_total = somme opérateurs": f["internet_total"] - f[["internet_iam", "internet_orange", "internet_inwi"]].sum(axis=1),
        "internet_total = somme technologies": f["internet_total"] - (
            f["adsl_total"] + f["mobile_total"] + ftth_in_total + f["leased_lines"] + f["other_offers"]),
    })
    res.index = df["period_raw"].values
    # La décomposition data_only/voix_data n'existe qu'à partir de 2011
    res.loc[df["mobile_data_only"].isna().values, "mobile_total = data_only + voix_data"] = float("nan")
    return res


def _x(df: pd.DataFrame):
    return range(len(df)), df["period_raw"]


def _ticks(ax, df: pd.DataFrame, step: int = 8):
    ax.set_xticks(range(0, len(df), step))
    ax.set_xticklabels(df["period_raw"].iloc[::step], rotation=45, ha="right")
    ax.grid(alpha=0.3)


def plot_overview(df: pd.DataFrame, out_dir: Path = FIG_DIR) -> list[Path]:
    """Génère les graphiques d'exploration et renvoie la liste des fichiers."""
    out_dir.mkdir(parents=True, exist_ok=True)
    x, _ = _x(df)
    paths = []

    # 1. Parc Internet total
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(x, df["internet_total"] / 1000, color="#1f4e79", lw=2)
    ax.set_title("Parc Internet total au Maroc (millions d'abonnements)")
    ax.set_ylabel("Millions")
    _ticks(ax, df)
    paths.append(out_dir / "01_internet_total.png")

    # 2. Par technologie (échelle log pour voir les petites séries)
    fig2, ax2 = plt.subplots(figsize=(10, 4))
    year = df["period_raw"].str[-4:].astype(int)
    for col, label in [("mobile_total", "Mobile"), ("adsl_total", "ADSL"),
                       ("leased_lines", "Liaisons louées"), ("other_offers", "Autres offres")]:
        ax2.plot(x, df[col], label=label)
    ax2.plot(x, df["ftth_total"] / 1000, label="FTTH (converti en milliers)", ls="--")
    ax2.axvline(list(year).index(FTTH_SEPARATE_FROM), color="grey", ls=":", lw=1)
    ax2.set_yscale("log")
    ax2.set_title("Parc par technologie (milliers, échelle log)")
    ax2.legend()
    _ticks(ax2, df)
    paths.append(out_dir / "02_par_technologie.png")

    # 3. Parts des opérateurs sur le total
    fig3, ax3 = plt.subplots(figsize=(10, 4))
    for col, label in [("internet_iam", "Maroc Telecom (IAM)"), ("internet_orange", "Orange (Médi Telecom)"),
                       ("internet_inwi", "inwi (Wana)")]:
        ax3.plot(x, df[col] / df["internet_total"] * 100, label=label)
    ax3.set_title("Part de marché Internet par opérateur (%)")
    ax3.set_ylabel("%")
    ax3.legend()
    _ticks(ax3, df)
    paths.append(out_dir / "03_parts_operateurs.png")

    # 4. Taux de pénétration
    fig4, ax4 = plt.subplots(figsize=(10, 4))
    ax4.plot(x, df["penetration_rate"] * 100, color="#2e7d32", lw=2)
    ax4.axhline(100, color="grey", ls=":", lw=1)
    ax4.set_title("Taux de pénétration de l'Internet (%) — disponible depuis T4-2010")
    _ticks(ax4, df)
    paths.append(out_dir / "04_penetration.png")

    for f, p in zip([fig, fig2, fig3, fig4], paths):
        f.tight_layout()
        f.savefig(p, dpi=110)
        plt.close(f)
    return paths
