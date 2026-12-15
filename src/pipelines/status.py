
import json
import os
import tempfile

from pathlib import Path
from datetime import datetime, timezone


ROOT = Path(__file__).resolve().parents[2]

PIPELINE_DIR = ROOT / "reports" / "ml" / "pipeline"

STATUS_PATH = PIPELINE_DIR / "pipeline_status.json"


def update_pipeline_status(status, **details):

    PIPELINE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    payload = {
        "project": "MarocConnect",
        "status": status,
        "updated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        **details
    }

    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=PIPELINE_DIR,
        suffix=".tmp",
        delete=False
    ) as file:

        temporary_path = Path(file.name)

        json.dump(
            payload,
            file,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        )

    try:

        os.replace(
            temporary_path,
            STATUS_PATH
        )

    finally:

        temporary_path.unlink(missing_ok=True)

    return payload


def get_pipeline_status():

    if not STATUS_PATH.exists():

        return {
            "status": "NOT_EXECUTED"
        }

    return json.loads(
        STATUS_PATH.read_text(encoding="utf-8")
    )
