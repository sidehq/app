import io
import json
import logging

import pytest

from backend_common.logging.context import request_id_ctx, user_id_ctx
from backend_common.logging.formatter import JsonLogFormatter
from backend_common.logging.logger import setup_logging


@pytest.fixture
def emit():
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonLogFormatter(service="test-service"))
    logger = logging.getLogger("test.formatter")
    logger.addHandler(handler)
    logger.propagate = False
    logger.setLevel(logging.DEBUG)

    def _emit(log) -> dict:
        stream.seek(0)
        stream.truncate()
        log(logger)
        return json.loads(stream.getvalue())

    yield _emit
    logger.removeHandler(handler)


def test_fixed_fields(emit):
    line = emit(lambda log: log.warning("something_happened"))

    assert line["severity"] == "WARNING"
    assert line["service"] == "test-service"
    assert line["logger"] == "test.formatter"
    assert line["message"] == "something_happened"
    assert line["timestamp"].endswith("+00:00")
    assert line["request_id"] is None
    assert line["user_id"] is None


def test_messages_with_quotes_stay_valid_json(emit):
    line = emit(lambda log: log.info('HTTP Request: GET "HTTP/1.1 200 OK"'))

    assert line["message"] == 'HTTP Request: GET "HTTP/1.1 200 OK"'


def test_extras_are_top_level_and_serialized(emit):
    line = emit(lambda log: log.info("event", extra={"job_id": 7, "payload": {"a": 1}, "when": object}))

    assert line["job_id"] == 7
    assert line["payload"] == {"a": 1}
    assert isinstance(line["when"], str)


def test_extras_cannot_override_formatter_fields(emit):
    line = emit(lambda log: log.info("event", extra={"service": "spoofed", "severity": "DEBUG"}))

    assert line["service"] == "test-service"
    assert line["severity"] == "INFO"


def test_request_and_user_ids_come_from_context(emit):
    request_token = request_id_ctx.set("req-1")
    user_token = user_id_ctx.set("user-1")
    try:
        line = emit(lambda log: log.info("event"))
    finally:
        request_id_ctx.reset(request_token)
        user_id_ctx.reset(user_token)

    assert line["request_id"] == "req-1"
    assert line["user_id"] == "user-1"


def test_exception_includes_the_traceback(emit):
    def log_failure(log):
        try:
            raise ValueError("boom")
        except ValueError:
            log.exception("failed")

    line = emit(log_failure)

    assert line["severity"] == "ERROR"
    assert "Traceback" in line["exception"]
    assert "ValueError: boom" in line["exception"]


def test_setup_logging_reads_level_and_silences_uvicorn_access(monkeypatch):
    root = logging.getLogger()
    previous = (root.level, root.handlers[:])
    monkeypatch.setenv("LOG_LEVEL", "debug")
    try:
        setup_logging(service="test-service")

        assert root.level == logging.DEBUG
        assert isinstance(root.handlers[0].formatter, JsonLogFormatter)
        assert logging.getLogger("uvicorn").handlers == []
        assert logging.getLogger("uvicorn").propagate is True
        assert not logging.getLogger("uvicorn.access").isEnabledFor(logging.INFO)
    finally:
        root.setLevel(previous[0])
        root.handlers[:] = previous[1]
