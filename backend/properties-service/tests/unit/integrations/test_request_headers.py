import uuid

import httpx
import pytest

from app.integrations.catalog.catalog_client import CatalogClient
from app.integrations.request_headers import request_id_headers
from backend_common.logging.context import request_id_ctx


@pytest.fixture
def request_id():
    token = request_id_ctx.set("req-1")
    yield "req-1"
    request_id_ctx.reset(token)


def test_no_header_outside_a_request():
    assert request_id_headers() == {}


def test_forwards_the_current_request_id(request_id):
    assert request_id_headers() == {"X-Request-ID": request_id}


async def test_catalog_client_sends_the_request_id(monkeypatch, request_id):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={})

    real_client = httpx.AsyncClient
    monkeypatch.setenv("CATALOG_URL", "http://catalog.test")
    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs)
    )

    await CatalogClient().get_neighborhood(neighborhood_id=uuid.uuid4())

    assert seen[0].headers["X-Request-ID"] == request_id
