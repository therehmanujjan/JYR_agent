"""Logging configuration for the application."""

import logging
import logging.config
from pathlib import Path

# Create logs directory if it doesn't exist
logs_dir = Path(__file__).parent.parent / "logs"
logs_dir.mkdir(exist_ok=True)

LOGGING_CONFIG = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "default": {
            "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            "datefmt": "%Y-%m-%d %H:%M:%S",
        },
        "detailed": {
            "format": "%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(funcName)s() - %(message)s",
            "datefmt": "%Y-%m-%d %H:%M:%S",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "level": "INFO",
            "formatter": "default",
            "stream": "ext://sys.stdout",
        },
        "file": {
            "class": "logging.handlers.RotatingFileHandler",
            "level": "DEBUG",
            "formatter": "detailed",
            "filename": str(logs_dir / "app.log"),
            "maxBytes": 10485760,  # 10 MB
            "backupCount": 5,
        },
        "webhook_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "level": "DEBUG",
            "formatter": "detailed",
            "filename": str(logs_dir / "webhook.log"),
            "maxBytes": 10485760,
            "backupCount": 5,
        },
    },
    "loggers": {
        "app": {
            "level": "DEBUG",
            "handlers": ["console", "file"],
        },
        "app.routers.webhook": {
            "level": "DEBUG",
            "handlers": ["console", "webhook_file"],
        },
        "app.llm_client": {
            "level": "INFO",
            "handlers": ["console", "file"],
        },
        "app.whatsapp_client": {
            "level": "INFO",
            "handlers": ["console", "file"],
        },
        "sqlalchemy.engine": {
            "level": "WARNING",
            "handlers": ["file"],
        },
    },
    "root": {
        "level": "INFO",
        "handlers": ["console", "file"],
    },
}


def configure_logging():
    """Configure application logging."""
    logging.config.dictConfig(LOGGING_CONFIG)
