import logging
import logging.config
import os

from backend_common.logging.formatter import JsonLogFormatter


def setup_logging(*, service: str) -> None:
    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {"json": {"()": JsonLogFormatter, "service": service}},
            "handlers": {
                "stdout": {
                    "class": "logging.StreamHandler",
                    "stream": "ext://sys.stdout",
                    "formatter": "json",
                }
            },
            "root": {"level": os.getenv("LOG_LEVEL", "INFO").upper(), "handlers": ["stdout"]},
            "loggers": {
                # Uvicorn installs its own plain-text handlers; route its logs through the JSON one.
                "uvicorn": {"handlers": [], "propagate": True},
                # Replaced by the request log in middleware/request_logging.
                "uvicorn.access": {"handlers": [], "propagate": False, "level": "WARNING"},
            },
        }
    )


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
