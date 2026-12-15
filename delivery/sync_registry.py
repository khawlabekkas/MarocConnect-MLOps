
import json
from pathlib import Path
from copy import deepcopy
from datetime import datetime, timezone

DELIVERY_DIR = Path(__file__).resolve().parent


def synchronize_registry(restoration_result, output_path):

    source_path = (
        DELIVERY_DIR / "reports" / "ml" / "active_model.json"
    )

    original = json.loads(
        source_path.read_text(encoding="utf-8")
    )

    synchronized = deepcopy(original)

    for role in ["champion", "challenger"]:

        restored = next(
            model
            for model in restoration_result["models"]
            if model["role"] == role
        )

        synchronized[role].update({
            "family": restored["family"],
            "configuration": restored["configuration"],
            "registered_name": restored["registered_name"],
            "version": restored["version"],
            "run_id": restored["run_id"],
            "original_run_id": restored["original_run_id"],
            "alias": role,
            "version_uri": restored["version_uri"],
            "model_uri": (
                f"models:/{restored['registered_name']}@{role}"
            ),
            "validation_metrics": restored["validation_metrics"]
        })

    synchronized["updated_at"] = (
        datetime.now(timezone.utc).isoformat()
    )

    synchronized["registry_restored"] = True

    output_path = Path(output_path)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path.write_text(
        json.dumps(
            synchronized,
            indent=4,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    return synchronized
