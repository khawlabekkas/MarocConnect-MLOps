"""Étape DVC « kpi » : internet_clean.csv -> indicateurs de marché.

Usage : python -m src.data.market
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from src.data.kpi import market_table, summary_kpis

CLEAN_PATH = Path("data/processed/internet_clean.csv")
MARKET_PATH = Path("data/processed/market_kpis.csv")
SUMMARY_PATH = Path("reports/kpi_summary.json")


def load_clean(path: Path = CLEAN_PATH) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["period_end"])
    df["period"] = pd.PeriodIndex(df["period"], freq="Q")
    return df


def main() -> None:
    df = load_clean()
    MARKET_PATH.parent.mkdir(parents=True, exist_ok=True)
    market_table(df).to_csv(MARKET_PATH, index=False, lineterminator="\n")
    SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_PATH.write_text(json.dumps(summary_kpis(df), ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    print(f"[kpi] {MARKET_PATH} + {SUMMARY_PATH}")


if __name__ == "__main__":
    main()
