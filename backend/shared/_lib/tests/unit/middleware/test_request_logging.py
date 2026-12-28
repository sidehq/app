import io
import json
import logging
import uuid
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient

from backend_common.logging.context import user_id_ctx
from backend_common.logging.formatter import JsonLogFormatter
from backend_common.middleware.request_logging import add_request_logging

USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


@pytest.fixture
def logs():
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonLogFormatter(service="test-service"))
    root = logging.getLogger()
    previous_level = root.level
    root.addHandler(handler)
    root.setLevel(logging.INFO)

    def _lines(message: str | None = None) -> list[dict]:
        lines = [json.loads(line) for line in stream.getvalue().splitlines()]
        return [line for line in lines if message is None or line["message"] == message]

    yield _lines
    root.removeHandler(handler)
    root.setLevel(previous_level)


@pytest.fixture
def client():
    app = FastAPI()
    add_request_logging(app)

    @app.get("/v1/health")
    async def health():
        return {"status": "ok"}

    @app.get("/v1/items/{item_id}")
    async def get_item(item_id: str, request: Request):
        request.state.principal = SimpleNamespace(sub=USER_ID)
        user_id_ctx.set(str(USER_ID))
        logging.getLogger("test.endpoint").info("inside_endpoint")
        return {"id": item_id}

    @app.get("/v1/missing")
    async def missing():
        raise HTTPException(status_code=404)

    @app.get("/v1/boom")
    async def boom():
        raise RuntimeError("boom")

    return TestClient(app)


def test_generates_a_request_id_when_none_is_sent(client):
    response = client.get("/v1/items/1")

    uuid.UUID(response.headers["X-Request-ID"])


def test_keeps_the_request_id_it_receives(client):
    response = client.get("/v1/items/1", headers={"X-Request-ID": "upstream-id"})

    assert response.headers["X-Request-ID"] == "upstream-id"


@pytest.mark.parametrize("received", ["has spaces", "x" * 129, "a/b"])
def test_replaces_a_malformed_request_id(client, received):
    response = client.get("/v1/items/1", headers={"X-Request-ID": received})

    uuid.UUID(response.headers["X-Request-ID"])


def test_every_line_of_the_request_shares_its_request_id(client, logs):
    client.get("/v1/items/42", headers={"X-Request-ID": "req-42"})

    inside, = logs("inside_endpoint")
    completed, = logs("request_completed")
    assert inside["request_id"] == completed["request_id"] == "req-42"
    assert inside["user_id"] == completed["user_id"] == str(USER_ID)


def test_logs_one_line_per_request_with_the_route_template(client, logs):
    client.get("/v1/items/42")

    completed, = logs("request_completed")
    assert completed["severity"] == "INFO"
    assert completed["method"] == "GET"
    assert completed["route"] == "/v1/items/{item_id}"
    assert completed["path"] == "/v1/items/42"
    assert completed["status"] == 200
    assert completed["duration_ms"] >= 0


def test_client_errors_are_warnings(client, logs):
    client.get("/v1/missing")

    completed, = logs("request_completed")
    assert completed["severity"] == "WARNING"
    assert completed["status"] == 404
    assert completed["user_id"] is None


def test_unhandled_errors_return_500_and_log_the_traceback(client, logs):
    response = client.get("/v1/boom", headers={"X-Request-ID": "req-boom"})

    assert response.status_code == 500
    assert response.json() == {"message": "Internal server error", "code": "INTERNAL_ERROR"}
    assert response.headers["X-Request-ID"] == "req-boom"
    error, = logs("unhandled_error")
    assert error["request_id"] == "req-boom"
    assert "RuntimeError: boom" in error["exception"]
    completed, = logs("request_completed")
    assert completed["severity"] == "ERROR"
    assert completed["status"] == 500


def test_health_checks_are_not_logged(client, logs):
    response = client.get("/v1/health")

    assert response.headers["X-Request-ID"]
    assert logs("request_completed") == []
