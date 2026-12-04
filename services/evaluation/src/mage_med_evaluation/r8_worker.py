"""Owned evaluation API startup; measure real SDK initialization before readiness."""

import os
from pathlib import Path
from time import perf_counter

from mage_med_backend.config import Settings
from mage_med_backend.operations.mlflow import local_client

from mage_med_evaluation.r8_exports import save_json


def main() -> None:
    settings = Settings()
    started = perf_counter()
    local_client(settings.runtime_mlflow_database, settings.runtime_mlflow_artifacts)
    save_json(
        Path(os.environ["MAGE_MED_R8_STARTUP_RECEIPT"]),
        {"synthetic": True, "sdk_initialization_ms": (perf_counter() - started) * 1000},
    )
    import uvicorn

    uvicorn.run(
        "mage_med_backend.main:app",
        host="127.0.0.1",
        port=int(os.environ["MAGE_MED_BACKEND_PORT"]),
        access_log=False,
    )


if __name__ == "__main__":
    main()
