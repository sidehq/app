import pytest
from fastapi import Response

from app.api.http.cookies import delete_auth_cookies, set_auth_cookies
from app.core.config.settings import settings
from app.services.auth.schemas.tokens import AuthTokens

TOKENS = AuthTokens(
    access_token="access",
    expires_in=123,
    refresh_token="refresh",
    refresh_expires_in=456,
    token_type="Bearer",
)


def _set_cookie_headers(response: Response) -> list[str]:
    return [value for key, value in response.raw_headers if key == b"set-cookie"]


@pytest.mark.parametrize("secure", [True, False])
def test_set_auth_cookies_follows_cookie_secure(monkeypatch, secure):
    monkeypatch.setattr(settings, "COOKIE_SECURE", secure)
    response = Response()

    set_auth_cookies(response=response, tokens=TOKENS)

    headers = _set_cookie_headers(response)
    assert len(headers) == 2
    assert all((b"; secure" in header.lower()) is secure for header in headers)
    assert all(b"httponly" in header.lower() for header in headers)


@pytest.mark.parametrize("secure", [True, False])
def test_delete_auth_cookies_follows_cookie_secure(monkeypatch, secure):
    monkeypatch.setattr(settings, "COOKIE_SECURE", secure)
    response = Response()

    delete_auth_cookies(response=response)

    headers = _set_cookie_headers(response)
    assert len(headers) == 2
    assert all((b"; secure" in header.lower()) is secure for header in headers)
