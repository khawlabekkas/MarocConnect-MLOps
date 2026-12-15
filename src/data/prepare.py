"""Étape DVC « prepare » : Excel brut -> internet_clean.csv validé.

Usage : python -m src.data.prepare
"""
from __future__ import annotations

import json
from pathlib import Path

from src.data.clean import clean, to_csv_ready
from src.data.ingest import RAW_PATH, load_raw
from src.data.validate import report, validate

CLEAN_PATH = Path("data/processed/internet_clean.csv")
VALIDATION_REPORT = Path("reports/validation_report.json")


def main(raw_path: Path = RAW_PATH, out_path: Path = CLEAN_PATH,
         report_path: Path = VALIDATION_REPORT) -> None:
    df = clean(load_raw(raw_path))
    results = validate(df)  # lève une erreur si un contrôle échoue
    out_path.parent.mkdir(parents=True, exist_ok=True)
    to_csv_ready(df).to_csv(out_path, index=False, lineterminator="\n")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report(results), ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    print(f"[prepare] {len(df)} trimestres -> {out_path} ({len(results)} contrôles OK)")


if __name__ == "__main__":
    main()
