
import pytest
import pandas as pd

from unittest.mock import Mock

from src.pipelines import data_tasks
from src.pipelines import ml_tasks
from src.pipelines import status
from src.pipelines import governance_tasks


@pytest.fixture(autouse=True)
def mock_prefect_logger(monkeypatch):

    for module in [
        data_tasks,
        ml_tasks,
        governance_tasks
    ]:

        monkeypatch.setattr(
            module,
            "get_run_logger",
            lambda: Mock()
        )


# 1. Detection des changements

@pytest.mark.parametrize(
    "current_hash,active_hash,expected",
    [
        ("abc", "abc", False),
        ("abc", "xyz", True),
        ("123", "123", False),
        ("123", "456", True)
    ]
)
def test_detect_changes(
    current_hash,
    active_hash,
    expected
):

    result = data_tasks.detect_changes.fn(
        current_hash,
        active_hash
    )

    assert result["dataset_changed"] == expected

    assert result["current_sha256"] == current_hash

    assert result["active_sha256"] == active_hash


# 2. Verification de la source

def test_source_available(tmp_path, monkeypatch):

    source = tmp_path / "source.xlsx"

    source.write_bytes(b"test content")

    monkeypatch.setattr(
        data_tasks,
        "RAW_PATH",
        source
    )

    result = data_tasks.check_source.fn()

    assert result["size_bytes"] > 0

    assert len(result["sha256"]) == 64


def test_source_missing(tmp_path, monkeypatch):

    monkeypatch.setattr(
        data_tasks,
        "RAW_PATH",
        tmp_path / "missing.xlsx"
    )

    with pytest.raises(FileNotFoundError):

        data_tasks.check_source.fn()


def test_source_empty(tmp_path, monkeypatch):

    source = tmp_path / "empty.xlsx"

    source.touch()

    monkeypatch.setattr(
        data_tasks,
        "RAW_PATH",
        source
    )

    with pytest.raises(ValueError):

        data_tasks.check_source.fn()


# 3. Validation des donnees

@pytest.mark.parametrize(
    "data",
    [
        {"period": ["2026Q1"]},

        {
            "period": ["2026Q1"],
            "total_internet": [None]
        },

        {
            "period": ["2026Q1"],
            "total_internet": [-100]
        },

        {
            "period": ["2026Q1", "2026Q1"],
            "total_internet": [100, 200]
        }
    ]
)
def test_invalid_dataset(tmp_path, data):

    path = tmp_path / "invalid.csv"

    pd.DataFrame(data).to_csv(
        path,
        index=False
    )

    with pytest.raises(ValueError):

        data_tasks.validate_data.fn(str(path))


# 4. Validation commune

@pytest.fixture
def common_predictions():

    rows = []

    for model in [
        "Naive",
        "Seasonal_Naive",
        "Holt_Winters",
        "Ridge",
        "Random_Forest",
        "XGBoost"
    ]:

        for horizon in [1, 2, 3, 4]:

            rows.append({
                "model": model,
                "fold": 1,
                "origin": "2025Q4",
                "period": f"2026Q{horizon}",
                "horizon": horizon,
                "actual": 1000 + horizon,
                "prediction": 1000
            })

    return pd.DataFrame(rows)


def test_common_validation(common_predictions):

    result = ml_tasks.verify_common_validation.fn(
        common_predictions
    )

    assert result["common_validation"] is True

    assert result["models"] == 6

    assert result["predictions_per_model"] == 4

    assert len(result["validation_sha256"]) == 64


def test_different_validation_windows(
    common_predictions
):

    common_predictions.loc[0, "actual"] = 9999

    with pytest.raises(AssertionError):

        ml_tasks.verify_common_validation.fn(
            common_predictions
        )


def test_missing_model(common_predictions):

    predictions = common_predictions.loc[
        common_predictions["model"] != "Ridge"
    ]

    with pytest.raises(ValueError):

        ml_tasks.verify_common_validation.fn(
            predictions
        )


# 5. Suivi du statut

@pytest.fixture
def temporary_status(tmp_path, monkeypatch):

    monkeypatch.setattr(
        status,
        "PIPELINE_DIR",
        tmp_path
    )

    monkeypatch.setattr(
        status,
        "STATUS_PATH",
        tmp_path / "pipeline_status.json"
    )


def test_initial_status(temporary_status):

    result = status.get_pipeline_status()

    assert result["status"] == "NOT_EXECUTED"


@pytest.mark.parametrize(
    "state",
    ["RUNNING", "COMPLETED", "FAILED"]
)
def test_pipeline_status(
    temporary_status,
    state
):

    status.update_pipeline_status(
        state,
        pipeline_run_id="test-run"
    )

    result = status.get_pipeline_status()

    assert result["status"] == state

    assert result["pipeline_run_id"] == "test-run"

    assert "updated_at" in result


# 6. Conservation du champion

def test_keep_champion(monkeypatch):

    active = {
        "champion": {
            "family": "Ridge",
            "version": "1"
        }
    }

    monkeypatch.setattr(
        governance_tasks,
        "get_active_model",
        lambda: active
    )

    result = governance_tasks.apply_promotion.fn(
        candidate={},
        selection={},
        decision={"approved": False}
    )

    assert result["status"] == "KEEP_CHAMPION"

    assert result["champion"]["family"] == "Ridge"

    assert result["champion"]["version"] == "1"
