"""Tests de l'API Membre 3 (base SQLite temporaire, migrations Alembic réelles)."""
import io
import os
import tempfile
from pathlib import Path

import pytest

_TMP = Path(tempfile.mkdtemp(prefix="marocconnect-test-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP / 'test.db').as_posix()}"
os.environ.pop("PREFECT_API_URL", None)
os.environ.pop("MLFLOW_TRACKING_URI", None)

from fastapi.testclient import TestClient  # noqa: E402

from backend.main import app  # noqa: E402
from backend.services import model_service  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def report_mode(monkeypatch):
    """Serving déterministe : prévisions pré-calculées par M2."""
    monkeypatch.setattr(model_service, "SERVING_MODE", "report")


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["services"]["database"]["status"] == "up"
    assert body["services"]["prefect"]["status"] == "disabled"


def test_kpis_and_history(client):
    k = client.get("/api/data/kpis").json()
    assert k["kpis"]["last_period"] == "2026Q3"
    h = client.get("/api/data/history").json()
    periods = [p["period"] for p in h["points"]]
    assert periods == sorted(periods) and periods[-1] == "2026Q3"


def test_active_model_is_m2_champion(client):
    active = client.get("/api/models/active").json()
    assert active["family"] == "Ridge" and active["role"] == "champion"
    assert len(client.get("/api/models").json()) >= 6


def test_forecast_contract(client, report_mode):
    r = client.get("/api/forecasts", params={"horizon": 4})
    assert r.status_code == 200
    body = r.json()
    assert body["model"] == "Ridge" and body["origin"] == "2026Q3"
    assert [p["horizon"] for p in body["predictions"]] == [1, 2, 3, 4]
    assert body["predictions"][0]["period"] == "2026Q4"
    assert all(p["prediction"] > 0 for p in body["predictions"])


def test_forecast_auto_falls_back_and_reports_source(client):
    body = client.get("/api/forecasts", params={"horizon": 2}).json()
    assert body["serving_source"] in ("mlflow", "portable", "report")
    if body["serving_source"] != "mlflow":
        assert body["fallback_reasons"]


@pytest.mark.parametrize("h", [0, 5, "x"])
def test_forecast_rejects_bad_horizon(client, h):
    assert client.get("/api/forecasts", params={"horizon": h}).status_code == 422


def test_predictions_are_persisted(client, report_mode):
    client.get("/api/forecasts", params={"horizon": 4})
    hist = client.get("/api/forecasts/history").json()
    assert {p["target_period"] for p in hist} >= {"2026Q4", "2027Q1", "2027Q2", "2027Q3"}


def test_rollback_changes_served_model(client, report_mode):
    before = client.get("/api/forecasts", params={"horizon": 1}).json()
    rolled = client.post("/api/models/rollback").json()
    assert rolled["family"] != before["model"]
    after = client.get("/api/forecasts", params={"horizon": 1}).json()
    assert after["model"] == rolled["family"]
    assert after["predictions"][0]["prediction"] != before["predictions"][0]["prediction"]
    # retour au champion
    back = client.post("/api/models/rollback").json()
    assert back["family"] == before["model"]
    kinds = [a["kind"] for a in client.get("/api/monitoring/alerts").json()]
    assert "rollback" in kinds


def test_actual_value_computes_error_and_alert(client, report_mode):
    pred = client.get("/api/forecasts", params={"horizon": 1}).json()["predictions"][0]
    actual = pred["prediction"] * 1.2  # erreur ~16,7 % -> alerte critique
    r = client.post("/api/monitoring/actuals", json={"period": pred["period"], "value": actual})
    assert r.status_code == 200
    errors = r.json()["errors"]
    assert errors and errors[0]["ape"] == pytest.approx(100 * 0.2 / 1.2, rel=1e-6)
    alerts = client.get("/api/monitoring/alerts", params={"only_open": True}).json()
    critical = [a for a in alerts if a["kind"] == "forecast_error" and a["level"] == "critical"]
    assert critical
    resolved = client.post(f"/api/monitoring/alerts/{critical[0]['id']}/resolve").json()
    assert resolved["resolved"] is True


def test_actual_rejects_bad_period(client):
    assert client.post("/api/monitoring/actuals", json={"period": "2026-10", "value": 1}).status_code == 422
    assert client.post("/api/monitoring/actuals", json={"period": "2026Q4", "value": -5}).status_code == 422


def test_simulation_replay(client):
    r = client.post("/api/monitoring/simulate")
    assert r.status_code == 200 and r.json()["replayed_predictions"] == 20
    summary = client.get("/api/monitoring/summary").json()
    assert summary["metrics"]["n"] >= 20
    assert {h["horizon"] for h in summary["metrics"]["by_horizon"]} == {1, 2, 3, 4}


def test_pipeline_status_has_steps(client):
    s = client.get("/api/pipeline/status").json()
    assert s["status"] in ("COMPLETED", "RUNNING", "FAILED", "NOT_EXECUTED")
    assert len(s["steps"]) == 8
    assert client.get("/api/pipeline/prefect/runs").json()["available"] is False


def test_upload_rejects_wrong_file(client):
    r = client.post("/api/data/upload", files={"file": ("notes.txt", io.BytesIO(b"hello"), "text/plain")})
    assert r.status_code == 422
    r = client.post(
        "/api/data/upload",
        files={"file": ("fake.xlsx", io.BytesIO(b"not an excel"), "application/octet-stream")},
    )
    assert r.status_code == 422


def test_model_comparison(client):
    c = client.get("/api/models/comparison").json()
    assert c["validation"] and c["test"]
    assert c["policy"]["selection_metric"] == "MAPE"


# --- Membre 1 : route /api/data/market (page Analyse du marché) ---
from backend.config import CLEAN_DATA_PATH  # noqa: E402
from backend.services import data_service  # noqa: E402


@pytest.mark.skipif(not CLEAN_DATA_PATH.exists(), reason="dataset DVC absent (dvc pull)")
def test_market_contract(client):
    r = client.get("/api/data/market")
    assert r.status_code == 200
    body = r.json()
    rows = body["rows"]
    assert len(rows) == 83 and rows[0]["period"] == "2006Q1" and rows[-1]["period"] == "2026Q3"
    last = rows[-1]
    for key in ("total_internet", "internet_inwi", "adsl_total", "ftth_total", "yoy_growth_pct", "hhi_operators"):
        assert last[key] is not None
    assert rows[0]["qoq_growth_pct"] is None  # pas de trimestre précédent
    assert [s["quarter"] for s in body["seasonality"]] == [1, 2, 3, 4]


def test_market_without_dataset_returns_503(client, monkeypatch):
    monkeypatch.setattr(data_service, "load_clean_dataset", lambda: None)
    r = client.get("/api/data/market")
    assert r.status_code == 503
    assert "dvc" in r.json()["detail"]


@pytest.mark.skipif(not CLEAN_DATA_PATH.exists(), reason="dataset DVC absent (dvc pull)")
def test_history_complete_with_dataset(client):
    h = client.get("/api/data/history").json()
    assert h["source"] == "dataset" and h["complete"] is True
    assert len(h["points"]) == 83


# --- Pages M2 : routes /api/models/details et /api/models/xai ---
def test_model_details(client):
    body = client.get("/api/models/details").json()
    families = {r["model"] for r in body["future_predictions"]}
    assert {"Ridge", "Holt_Winters", "XGBoost"} <= families
    assert {r["horizon"] for r in body["validation_by_horizon"]} == {1, 2, 3, 4}
    assert all(r["actual"] is not None for r in body["test_predictions"])


def test_model_xai(client):
    body = client.get("/api/models/xai").json()
    assert body["model_card"]["model_details"]["name"] == "Ridge_Optimized"
    assert body["shap_global"][0]["feature"] == "lag_1"
    assert len(body["shap_local"]) == 12
