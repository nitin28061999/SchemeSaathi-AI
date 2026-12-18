import json
import logging
from datetime import UTC, datetime

from app.core.request_context import request_id_var

SAFE_EXTRA_FIELDS = (
    "request_id",
    "event",
    "method",
    "path",
    "status_code",
    "duration_ms",
    "case_id",
    "outcome",
)


class RequestContextFilter(logging.Filter):
    """Attach the current request ID to log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        if not getattr(record, "request_id", None):
            record.request_id = request_id_var.get()

        return True


class JsonFormatter(logging.Formatter):
    """Format log records as privacy-conscious JSON."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.fromtimestamp(
                record.created,
                tz=UTC,
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        for field in SAFE_EXTRA_FIELDS:
            value = getattr(record, field, None)

            if value is not None:
                payload[field] = value

        return json.dumps(payload, default=str)


def configure_logging(level: int = logging.INFO) -> None:
    """Configure a shared JSON logging handler."""

    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    already_configured = any(
        getattr(handler, "_scheme_saathi_json", False)
        for handler in root_logger.handlers
    )

    if already_configured:
        return

    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    handler.addFilter(RequestContextFilter())
    setattr(handler, "_scheme_saathi_json", True)

    root_logger.addHandler(handler)
