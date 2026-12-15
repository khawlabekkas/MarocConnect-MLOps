
import hashlib
import shutil

from pathlib import Path

import pandas as pd

from prefect import flow, get_run_logger
from prefect.runtime import flow_run

from src.pipelines.data_tasks import (
    check_source,
    prepare_data,
    validate_data,
    check_dvc,
    detect_changes
)

from src.pipelines.ml_tasks import (
    prepare_temporal_data,
    train_and_evaluate,
    calculate_validation_metrics,
    verify_common_validation,
    evaluate_incumbent
)

from src.pipelines.registry_tasks import (
    log_validation_runs,
    register_candidate
)

from src.pipelines.governance_tasks import (
    select_challenger,
    validate_candidate,
    decide_promotion,
    apply_promotion
)

from src.pipelines.status import (
    update_pipeline_status
)

from src.models.governance import (
    evaluate_promotion
)

from src.models.serving import (
    predict,
    get_active_model
)


ROOT = Path(__file__).resolve().parents[2]

PARAMS_PATH = ROOT / "params.yaml"


@flow(
    name="MarocConnect MLOps Pipeline",
    log_prints=True
)
def marocconnect_pipeline(force_retrain=False):

    logger = get_run_logger()

    pipeline_run_id = str(flow_run.id)

    update_pipeline_status(
        "RUNNING",
        pipeline_run_id=pipeline_run_id,
        stage="initialisation"
    )

    try:

        free_gb = (
            shutil.disk_usage(ROOT).free / 1024**3
        )

        if free_gb < 5:

            raise RuntimeError(
                "Espace disque insuffisant : "
                f"{free_gb:.2f} Go disponibles."
            )

        # 1. Ingestion et validation

        source = check_source()

        data_path = prepare_data()

        quality = validate_data(data_path)

        dvc_info = check_dvc()

        active = get_active_model()

        changes = detect_changes(
            dvc_info["dataset_sha256"],
            active["dataset_sha256"]
        )

        config_hash = hashlib.sha256(
            PARAMS_PATH.read_bytes()
        ).hexdigest()

        config_changed = (
            config_hash != active.get("config_sha256")
        )

        # 2. Detection des changements

        if (
            not changes["dataset_changed"]
            and not config_changed
            and not force_retrain
        ):

            forecast = predict(4)

            logger.info(
                "Dataset et configuration inchanges."
            )

            return update_pipeline_status(
                "COMPLETED",
                pipeline_run_id=pipeline_run_id,
                decision="SKIP_RETRAINING",
                dataset_changed=False,
                config_changed=False,
                champion=active["champion"],
                run_id=forecast["run_id"],
                forecasts=forecast["predictions"]
            )

        # 3. Entrainement et evaluation

        update_pipeline_status(
            "RUNNING",
            pipeline_run_id=pipeline_run_id,
            stage="training"
        )

        temporal = prepare_temporal_data(data_path)

        predictions = train_and_evaluate(temporal)

        metrics = calculate_validation_metrics(
            predictions
        )

        validation = verify_common_validation(
            predictions
        )

        incumbent = evaluate_incumbent(temporal)

        # Verification des fenetres du champion

        keys = [
            "fold",
            "origin",
            "period",
            "horizon",
            "actual"
        ]

        reference = (
            predictions.groupby("model")
            .get_group(predictions["model"].iloc[0])[keys]
            .sort_values(keys)
            .reset_index(drop=True)
        )

        incumbent_windows = (
            incumbent["predictions"][keys]
            .sort_values(keys)
            .reset_index(drop=True)
        )

        pd.testing.assert_frame_equal(
            reference,
            incumbent_windows
        )

        # 4. Tracking MLflow

        run_ids = log_validation_runs(
            temporal,
            predictions,
            metrics,
            validation
        )

        # 5. Selection du candidat

        selection = select_challenger(
            metrics,
            temporal,
            incumbent["metrics"]
        )

        # Filtrage preliminaire des performances

        preliminary = evaluate_promotion(
            champion_metrics=selection["champion_metrics"],
            challenger_metrics=selection["candidate_metrics"],
            common_validation=True,
            valid_predictions=True,
            registry_available=True,
            traceability_valid=True
        )

        # 6. Registry et promotion conditionnelle

        if preliminary["approved"]:

            family = selection["family"]

            candidate = register_candidate(
                family,
                data_path,
                temporal,
                run_ids[family]
            )

            candidate_checks = validate_candidate(
                candidate
            )

            decision = decide_promotion(
                selection,
                candidate_checks,
                validation
            )

            promotion = apply_promotion(
                candidate,
                selection,
                decision
            )

        else:

            decision = {
                **preliminary,
                "stage": "performance_screening",
                "operational_checks_performed": False
            }

            promotion = {
                "status": "KEEP_CHAMPION",
                "champion": active["champion"]
            }

        # 7. Verification du modele actif

        forecast = predict(4)

        return update_pipeline_status(
            "COMPLETED",
            pipeline_run_id=pipeline_run_id,
            decision=promotion["status"],
            dataset_changed=changes["dataset_changed"],
            config_changed=config_changed,
            champion=promotion["champion"],
            run_id=forecast["run_id"],
            validation_run_ids=run_ids,
            promotion_decision=decision,
            forecasts=forecast["predictions"]
        )

    except Exception as error:

        update_pipeline_status(
            "FAILED",
            pipeline_run_id=pipeline_run_id,
            error=str(error)
        )

        logger.error(str(error))

        raise
