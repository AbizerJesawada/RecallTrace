"""Tests for optional JSON logging."""

import json
import logging

from recalltrace.ops.logging import JsonFormatter, configure_logging


def make_record(message: str) -> logging.LogRecord:
    return logging.LogRecord(
        name="recalltrace.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg=message,
        args=(),
        exc_info=None,
    )


def test_json_formatter_merges_structured_events():
    record = make_record(json.dumps({"event": "request", "status": 200}))
    payload = json.loads(JsonFormatter().format(record))
    assert payload["event"] == "request"
    assert payload["status"] == 200
    assert payload["logger"] == "recalltrace.test"
    assert payload["level"] == "INFO"
    assert "timestamp" in payload


def test_json_formatter_wraps_plain_messages():
    payload = json.loads(JsonFormatter().format(make_record("hello")))
    assert payload["message"] == "hello"


def test_configure_logging_is_opt_in_and_idempotent():
    root = logging.getLogger()
    before = list(root.handlers)
    try:
        assert configure_logging({"RECALLTRACE_LOG_FORMAT": "plain"}) is False
        assert configure_logging({"RECALLTRACE_LOG_FORMAT": "json"}) is True
        count = len(root.handlers)
        assert configure_logging({"RECALLTRACE_LOG_FORMAT": "json"}) is True
        assert len(root.handlers) == count
    finally:
        root.handlers[:] = before
