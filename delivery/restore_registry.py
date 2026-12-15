
import json
from pathlib import Path

import mlflow
import pandas as pd
from mlflow.tracking import MlflowClient

DELIVERY_DIR = Path(__file__).resolve().parent


def restore_registry(tracking_uri):

    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_registry_uri(tracking_uri)

    client = MlflowClient(
        tracking_uri=tracking_uri,
        registry_uri=tracking_uri
    )

    metadata = json.loads(
        (DELIVERY_DIR / "registry_restore.json")
        .read_text(encoding="utf-8")
    )

    # Protection contre les restaurations en double
    existing_names = {
        model.name
        for model in client.search_registered_models()
    }

    expected_names = {
        entry["registered_name"]
        for entry in metadata["models"]
    }

    if existing_names.intersection(expected_names):
        raise RuntimeError(
            "Des modèles MarocConnect existent déjà "
            "dans ce registre. Utiliser un registre neuf."
        )

    mlflow.set_experiment(metadata["experiment"])

    restored_models = []

    for entry in metadata["models"]:

        family = entry["family"]

        model_path = DELIVERY_DIR / entry["relative_path"]

        local_model = mlflow.pyfunc.load_model(
            str(model_path)
        )

        with mlflow.start_run(
            run_name=f"{family}_Restored"
        ) as run:

            mlflow.log_params({
                "family": family,
                "configuration": entry["configuration"],
                "training_end": metadata["training_end"]
            })

            mlflow.log_metrics({
                f"validation_{key}": value
                for key, value
                in entry["validation_metrics"].items()
            })

            mlflow.log_metrics({
                f"test_{key}": value
                for key, value
                in entry["test_metrics"].items()
            })

            tags = {
                "phase": "registry_restoration",
                "original_run_id": entry["run_id"],
                "original_version": str(entry["version"]),
                "dataset_sha256": metadata["dataset_sha256"],
                "training_end": metadata["training_end"],
                "test_used_for_selection": "false"
            }

            if metadata.get("config_sha256"):
                tags["config_sha256"] = metadata["config_sha256"]

            mlflow.set_tags(tags)

            mlflow.log_artifacts(
                str(model_path),
                artifact_path="model"
            )

            run_id = run.info.run_id

        registered = mlflow.register_model(
            model_uri=f"runs:/{run_id}/model",
            name=entry["registered_name"]
        )

        version = str(registered.version)

        version_uri = (
            f"models:/{entry['registered_name']}/{version}"
        )

        restored_model = mlflow.pyfunc.load_model(
            version_uri
        )

        model_input = pd.DataFrame({"horizon": [4]})

        pd.testing.assert_frame_equal(
            local_model.predict(model_input),
            restored_model.predict(model_input),
            check_exact=False,
            rtol=1e-9,
            atol=1e-6
        )

        role = "candidate"

        if family == metadata["champion_family"]:
            role = "champion"

        elif family == metadata["challenger_family"]:
            role = "challenger"

        if role in ["champion", "challenger"]:

            client.set_registered_model_alias(
                entry["registered_name"],
                role,
                version
            )

        client.set_model_version_tag(
            entry["registered_name"],
            version,
            "governance_role",
            role
        )

        restored_models.append({
            "family": family,
            "configuration": entry["configuration"],
            "registered_name": entry["registered_name"],
            "version": version,
            "run_id": run_id,
            "original_run_id": entry["run_id"],
            "version_uri": version_uri,
            "role": role,
            "validation_metrics": entry["validation_metrics"]
        })

        print(f"{family} : RESTORED")

    result = {
        "project": "MarocConnect",
        "status": "RESTORED",
        "tracking_uri": tracking_uri,
        "models": restored_models
    }

    return result
