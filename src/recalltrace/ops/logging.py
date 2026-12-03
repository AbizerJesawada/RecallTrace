"""Optional structured logging for deployments.

The application already emits one JSON object per request and per security
rejection. This module can wrap those messages in an envelope with a timestamp
and level, so a log collector can parse every line without a special parser.
Plain logging remains the default for local development and tests.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
import os
from typing import Mapping


_MARKER = "_recalltrace_json_handler"

_LEVELS = {
    "CRITICAL": logging.CRITICAL,
    "ERROR": logging.ERROR,
    "WARNING": logging.WARNING,
    "INFO": logging.INFO,
    "DEBUG": logging.DEBUG,
}


class JsonFormatter(logging.Formatter):
    """Render a log record as one JSON object."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(
                record.created, tz=timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
        }
        message = record.getMessage()
        try:
            parsed = json.loads(message)
        except (TypeError, ValueError):
            parsed = None
        if isinstance(parsed, dict):
            payload.update(parsed)
        else:
            payload["message"] = message

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, separators=(",", ":"), default=str)


def configure_logging(environ: Mapping[str, str] | None = None) -> bool:
    """Install a JSON handler when ``RECALLTRACE_LOG_FORMAT=json``.

    Returns ``True`` when JSON logging is active. Calling the function more than
    once does not add duplicate handlers.
    """

    source = os.environ if environ is None else environ
    if source.get("RECALLTRACE_LOG_FORMAT", "plain").strip().lower() != "json":
        return False

    root = logging.getLogger()
    for handler in root.handlers:
        if getattr(handler, _MARKER, False):
            return True

    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    setattr(handler, _MARKER, True)
    root.addHandler(handler)
    root.setLevel(
        _LEVELS.get(
            source.get("RECALLTRACE_LOG_LEVEL", "INFO").strip().upper(),
            logging.INFO,
        )
    )
    return True


__all__ = ["JsonFormatter", "configure_logging"]
