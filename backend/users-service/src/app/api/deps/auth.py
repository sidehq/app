import os

from fastapi import Request

from app.core.exceptions.auth import MissingCookieException
from app.services.auth.schemas.tokens import RefreshToken
from backend_common.auth.jwt_auth import JwtAuth

jwks_url = os.getenv("KC_JWKS_URL")
issuer = os.getenv("KC_ISSUER")
oidc_audience = os.getenv("OIDC_AUDIENCE")

if not jwks_url:
    raise RuntimeError("JWKS URL is not set")
if not issuer:
    raise RuntimeError("ISSUER is not set")
if not oidc_audience:
    raise RuntimeError("OIDC_AUDIENCE is not set")

auth = JwtAuth(jwks_url=jwks_url, issuer=issuer, audience=oidc_audience)

get_current_principal = auth.get_current_principal


async def get_refresh_token_from_cookie(request: Request) -> RefreshToken:
    token = request.cookies.get("refresh_token")
    if not token:
        raise MissingCookieException(cause=ValueError("Missing refresh token cookie"))
    return RefreshToken(refresh_token=token)


async def get_refresh_token_from_cookie_optional(request: Request) -> RefreshToken | None:
    token = request.cookies.get("refresh_token")
    if not token:
        return None
    return RefreshToken(refresh_token=token)
