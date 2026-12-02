"""Privacy-conscious structured logging configuration."""

import json
import logging
from datetime import UTC, datetime
from typing import Any

_STANDARD_LOG_RECORD_FIELDS = frozenset(logging.makeLogRecord({}).__dict__)


class JsonFormatter(logging.Formatter):
    """Serialize logs as JSON without adding request or clinical payloads."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key not in _STANDARD_LOG_RECORD_FIELDS and key not in {"message", "asctime"}:
                payload[key] = value
        if record.exc_info:
            exception_type = record.exc_info[0]
            if exception_type is not None:
                payload["exception_type"] = exception_type.__name__
        return json.dumps(payload, default=str, separators=(",", ":"))


def configure_logging(level: str) -> None:
    """Install a single structured root handler."""

    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)
    # Alembic's fileConfig can disable preexisting loggers in this process.
    # Restore application logs; access entries use route templates, never identifiers.
    for name, application_logger in logging.Logger.manager.loggerDict.items():
        if name.startswith("mage_med_") and isinstance(application_logger, logging.Logger):
            application_logger.disabled = False
    # Uvicorn's default access line includes raw paths and patient identifiers.
    logging.getLogger("uvicorn.access").disabled = True
    for name in ("httpx", "httpx2", "httpcore", "neo4j", "mcp", "a2a"):
        logging.getLogger(name).setLevel(logging.WARNING)
