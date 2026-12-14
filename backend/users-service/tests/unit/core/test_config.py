from unittest.mock import patch


def test_settings_loads_front_base_url():
    with patch.dict("os.environ", {"FRONT_BASE_URL": "https://example.com"}, clear=False):
        # Note: Settings is instantiated at import time, so we test the class directly
        from app.core.config.settings import Settings

        with patch.dict("os.environ", {"FRONT_BASE_URL": "https://test.com"}):
            s = Settings()
            assert s.FRONT_BASE_URL == "https://test.com"


def test_settings_cache_ttl_default():
    with patch.dict("os.environ", {"FRONT_BASE_URL": "https://example.com"}, clear=False):
        from app.core.config.settings import Settings

        with patch.dict("os.environ", {"FRONT_BASE_URL": "https://test.com"}):
            s = Settings()
            assert s.CACHE_REACTIVATION_TTL_SECONDS == 900


def test_settings_cache_ttl_custom():
    with patch.dict("os.environ", {
        "FRONT_BASE_URL": "https://example.com",
        "CACHE_REACTIVATION_TTL_SECONDS": "1800"
    }):
        from app.core.config.settings import Settings
        s = Settings()
        assert s.CACHE_REACTIVATION_TTL_SECONDS == 1800


def test_settings_cors_origins_default_to_local_dev(monkeypatch):
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    from app.core.config.settings import Settings

    assert Settings().CORS_ORIGINS == ["http://localhost:8080", "http://127.0.0.1:8080"]


def test_settings_cors_origins_from_env(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", " https://app.example.com , https://admin.example.com,")
    from app.core.config.settings import Settings

    assert Settings().CORS_ORIGINS == ["https://app.example.com", "https://admin.example.com"]


def test_settings_cookie_secure_defaults_to_false(monkeypatch):
    monkeypatch.delenv("COOKIE_SECURE", raising=False)
    from app.core.config.settings import Settings

    assert Settings().COOKIE_SECURE is False


def test_settings_cookie_secure_from_env(monkeypatch):
    monkeypatch.setenv("COOKIE_SECURE", "True")
    from app.core.config.settings import Settings

    assert Settings().COOKIE_SECURE is True
