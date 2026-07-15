"""Structured JSON logger for the simulator."""

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any


class JsonFormatter(logging.Formatter):
    """Format log records as JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        if record.exc_info and record.exc_info[0]:
            log_entry["exception"] = self.formatException(record.exc_info)
        extras = {k: v for k, v in record.__dict__.items()
                  if k not in ("name", "msg", "args", "created", "filename",
                               "funcName", "levelname", "levelno", "lineno",
                               "module", "msecs", "pathname", "process",
                               "processName", "relativeCreated", "stack_info",
                               "exc_info", "exc_text", "thread", "threadName")}
        if extras:
            log_entry["extra"] = extras
        return json.dumps(log_entry, ensure_ascii=False, default=str)


def setup_logger(name: str = "simulator", level: str = "INFO",
                 json_format: bool = True) -> logging.Logger:
    """Create and configure a logger instance.

    Args:
        name: Logger name.
        level: Log level (DEBUG, INFO, WARNING, ERROR).
        json_format: If True, output JSON; otherwise plain text.

    Returns:
        Configured logging.Logger instance.
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper()))
    logger.handlers.clear()
    logger.propagate = False

    handler = logging.StreamHandler(sys.stdout)
    if json_format:
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        ))
    logger.addHandler(handler)
    return logger
