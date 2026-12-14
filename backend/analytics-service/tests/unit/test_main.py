from fastapi.testclient import TestClient

from app.main import create_app


def test_the_front_can_read_the_request_id():
    response = TestClient(create_app()).get(
        "/v1/health", headers={"Origin": "http://localhost:8080", "X-Request-ID": "req-1"}
    )

    assert response.headers["X-Request-ID"] == "req-1"
    assert response.headers["Access-Control-Expose-Headers"] == "X-Request-ID"
