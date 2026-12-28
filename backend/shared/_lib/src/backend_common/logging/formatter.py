import json
import logging
from datetime import datetime, timezone

from backend_common.logging.context import request_id_ctx, user_id_ctx

# Attributes logging puts on every record, plus uvicorn's ANSI copy of the message.
RECORD_ATTRS = frozenset(
    logging.LogRecord("", 0, "", 0, "", None, None).__dict__
) | {"asctime", "message", "taskName", "color_message"}

# Written by the formatter itself; an `extra=` key with one of these names is dropped.
FORMATTER_FIELDS = frozenset(
    {"timestamp", "severity", "service", "logger", "message", "request_id", "user_id", "exception", "stack"}
)


class JsonLogFormatter(logging.Formatter):
    """One JSON object per line. `severity` is the field Cloud Logging and Loki read as the level."""

    def __init__(self, *, service: str) -> None:
        super().__init__()
        self.service = service

    def format(self, record: logging.LogRecord) -> str:
        log = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "severity": record.levelname,
            "service": self.service,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_ctx.get(),
            "user_id": user_id_ctx.get(),
        }

        for key, value in record.__dict__.items():
            if key not in RECORD_ATTRS and key not in FORMATTER_FIELDS:
                log[key] = value

        if record.exc_info:
            log["exception"] = self.formatException(record.exc_info)
        if record.stack_info:
            log["stack"] = self.formatStack(record.stack_info)

        return json.dumps(log, ensure_ascii=False, default=str)
