"""Exposition des fonctions du Membre 1 (données, KPI, validation, ingestion).

M3 ne réimplémente pas le pipeline data : il appelle src.data.* quand le dataset
propre est disponible (après `dvc pull` / `dvc repro`), sinon il sert les rapports
versionnés par M1 et l'indique dans le champ `source`.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pandas as pd

from backend.config import CLEAN_DATA_PATH, ML_REPORTS_DIR, RAW_DATA_PATH, REPORTS_DIR


class DataUnavailable(RuntimeError):
    pass


def load_clean_dataset() -> pd.DataFrame | None:
    if not CLEAN_DATA_PATH.exists():
        return None
    from src.data.market import load_clean

    return load_clean(CLEAN_DATA_PATH)


def _read_json(path: Path) -> dict:
    if not path.exists():
        raise DataUnavailable(f"Rapport introuvable : {path.relative_to(REPORTS_DIR.parent)}")
    return json.loads(path.read_text(encoding="utf-8"))


def get_kpis() -> dict:
    df = load_clean_dataset()
    if df is not None:
        from src.data.kpi import summary_kpis

        return {"source": "dataset", "kpis": summary_kpis(df)}
    return {"source": "report", "kpis": _read_json(REPORTS_DIR / "kpi_summary.json")}


def get_validation_report() -> dict:
    return _read_json(REPORTS_DIR / "validation_report.json")


def get_history() -> dict:
    """Série historique de Q (total_internet), en abonnements, triée par période."""
    df = load_clean_dataset()
    if df is not None:
        points = [
            {"period": str(p), "total_internet": float(v)}
            for p, v in zip(df["period"], df["total_internet"])
            if pd.notna(v)
        ]
        return {"source": "dataset", "complete": True, "points": points}

    # Repli : valeurs réelles présentes dans les rapports d'évaluation de M2.
    frames = []
    for name in ("validation_predictions.csv", "test_predictions.csv"):
        path = ML_REPORTS_DIR / name
        if path.exists():
            frames.append(pd.read_csv(path, usecols=["period", "actual"]))
    if not frames:
        raise DataUnavailable("Ni dataset propre ni rapports d'évaluation disponibles.")
    actuals = (
        pd.concat(frames)
        .dropna()
        .drop_duplicates(subset="period")
        .assign(_p=lambda d: pd.PeriodIndex(d["period"], freq="Q"))
        .sort_values("_p")
    )
    points = [{"period": p, "total_internet": float(v)} for p, v in zip(actuals["period"], actuals["actual"])]
    return {"source": "report", "complete": False, "points": points}


MARKET_COLUMNS = [
    "total_internet", "internet_iam", "internet_orange", "internet_inwi",
    "adsl_total", "mobile_total", "ftth_total",
]


def get_market() -> dict:
    """Indicateurs de marché trimestriels (fonctions M1 : src.data.kpi).

    Nécessite le dataset propre (dvc pull / dvc repro) : les rapports M2 ne contiennent
    pas le détail par opérateur et par technologie.
    """
    df = load_clean_dataset()
    if df is None:
        raise DataUnavailable(
            "Dataset propre absent (data/processed/internet_clean.csv) : lancez `dvc pull` ou `dvc repro`."
        )
    from src.data.kpi import market_table

    table = market_table(df)
    for col in MARKET_COLUMNS:
        table[col] = pd.to_numeric(df[col], errors="coerce").astype(float).values
    table["quarter"] = df["quarter"].values

    recent = table[table["period"] >= "2016Q1"]
    seasonality = [
        {"quarter": int(q), "mean_qoq_pct": round(float(g.mean()), 2), "median_qoq_pct": round(float(g.median()), 2)}
        for q, g in recent.groupby("quarter")["qoq_growth_pct"]
    ]
    rows = table.astype(object).where(table.notna(), None).to_dict(orient="records")
    return {"source": "dataset", "rows": rows, "seasonality": seasonality}


def validate_upload(content: bytes, filename: str, save: bool = False) -> dict:
    """Valide un fichier ANRT avec les fonctions de M1 ; le sauvegarde dans data/raw si demandé.

    Lève ValueError (fichier rejeté) avec le détail des contrôles en échec.
    """
    if not filename.lower().endswith((".xlsx", ".xls")):
        raise ValueError("Format refusé : un fichier Excel ANRT (.xlsx) est attendu.")

    from src.data.clean import clean
    from src.data.ingest import load_raw
    from src.data.validate import report, run_checks

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "upload.xlsx"
        path.write_bytes(content)
        try:
            df = clean(load_raw(path))
        except Exception as exc:  # noqa: BLE001 - toute erreur de lecture = fichier rejeté
            raise ValueError(f"Lecture impossible : {exc}") from exc

    result = report(run_checks(df))
    result["n_quarters"] = int(len(df))
    result["first_period"] = str(df["period"].iloc[0]) if len(df) else None
    result["last_period"] = str(df["period"].iloc[-1]) if len(df) else None
    result["saved"] = False

    if not result["passed"]:
        failed = [c for c in result["checks"] if not c["passed"]]
        raise ValueError(json.dumps({"message": "Fichier rejeté par la validation M1", "failed": failed}))

    if save:
        RAW_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
        RAW_DATA_PATH.write_bytes(content)
        result["saved"] = True
    return result
