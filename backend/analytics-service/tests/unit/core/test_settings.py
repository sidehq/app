from app.core.config.settings import Settings


def test_cors_origins_default_to_local_dev(monkeypatch):
    monkeypatch.delenv("CORS_ORIGINS", raising=False)

    assert Settings().cors_origins == ["http://localhost:8080", "http://127.0.0.1:8080"]


def test_cors_origins_from_env(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", " https://app.example.com , https://admin.example.com,")

    assert Settings().cors_origins == ["https://app.example.com", "https://admin.example.com"]
