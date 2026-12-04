"""Shared local-only MLflow destination boundary for evaluation and runtime tracking."""

import os
import sqlite3
from pathlib import Path
from typing import Any


def local_client(database: Path, artifact_root: Path) -> Any:
    # Set before MLflow import. Never enable autologging or system metrics.
    os.environ.update(
        MLFLOW_DISABLE_TELEMETRY="true",
        DO_NOT_TRACK="true",
        MLFLOW_ENABLE_SYSTEM_METRICS_LOGGING="false",
        MLFLOW_DISABLE_AGENT_HINT="1",
    )
    database = database.resolve()
    if database.is_file():
        with sqlite3.connect("file:" + database.as_posix() + "?mode=ro", uri=True) as connection:
            tables = {
                r[0]
                for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
        if tables & {"patients", "harness_workflows", "local_users"}:
            raise ValueError("clinical_store_cannot_be_tracking_destination")
    database.parent.mkdir(parents=True, exist_ok=True)
    artifact_root.resolve().mkdir(parents=True, exist_ok=True)
    from mlflow import MlflowClient

    return MlflowClient(tracking_uri="sqlite:///" + database.as_posix())


def require_local_artifacts(uri: str) -> None:
    """Reject an inherited remote artifact location before any upload."""
    from urllib.parse import urlsplit

    location = urlsplit(uri)
    if location.scheme != "file" or location.netloc not in {"", "localhost"}:
        raise ValueError("tracking_artifacts_must_be_local")
