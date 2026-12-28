import time
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from jwt import PyJWKClientConnectionError

from backend_common.auth.jwt_auth import JwtAuth
from backend_common.exceptions.auth import (
    ForbiddenError,
    IdentityProviderUnavailableError,
    UnauthorizedError,
)

ISSUER = "http://keycloak.test/realms/test"
AUDIENCE = "test-audience"
SUB = "00000000-0000-0000-0000-000000000001"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def auth():
    auth = JwtAuth(jwks_url=f"{ISSUER}/certs", issuer=ISSUER, audience=AUDIENCE)
    auth._jwks_client = MagicMock()
    auth._jwks_client.get_signing_key_from_jwt.return_value = SimpleNamespace(key=KEY.public_key())
    return auth


def token(key=KEY, **claims) -> str:
    payload = {"sub": SUB, "iss": ISSUER, "aud": AUDIENCE, "exp": time.time() + 60, **claims}
    return jwt.encode({k: v for k, v in payload.items() if v is not None}, key, algorithm="RS256")


def request_with(access_token: str | None):
    cookies = {"access_token": access_token} if access_token else {}
    return SimpleNamespace(cookies=cookies, state=SimpleNamespace())


async def test_a_valid_token_becomes_a_principal(auth):
    request = request_with(token(email="a@b.co", email_verified=True, realm_access={"roles": ["admin"]}))

    principal = await auth.get_current_principal(request)

    assert principal.sub == uuid.UUID(SUB)
    assert principal.email == "a@b.co"
    assert principal.email_verified is True
    assert principal.roles == ["admin"]
    assert request.state.principal is principal


@pytest.mark.parametrize(
    ("access_token", "detail"),
    [
        (None, "Missing access_token cookie"),
        (token(exp=time.time() - 60), "Token expired"),
        (token(aud="other"), "Invalid token claims"),
        (token(iss="http://other"), "Invalid token claims"),
        (token(key=OTHER_KEY), "Invalid token signature"),
        (token(sub=None), "Missing sub claim"),
        (token(sub="not-a-uuid"), "Invalid sub claim"),
    ],
)
async def test_an_invalid_token_is_unauthorized(auth, access_token, detail):
    with pytest.raises(UnauthorizedError) as exc:
        await auth.get_current_principal(request_with(access_token))

    assert exc.value.context == {"detail": detail}


async def test_a_malformed_token_is_unauthorized():
    auth = JwtAuth(jwks_url=f"{ISSUER}/certs", issuer=ISSUER, audience=AUDIENCE)

    with pytest.raises(UnauthorizedError):
        await auth.get_current_principal(request_with("not-a-jwt"))


async def test_an_unreachable_jwks_is_not_unauthorized(auth):
    auth._jwks_client.get_signing_key_from_jwt.side_effect = PyJWKClientConnectionError("down")

    with pytest.raises(IdentityProviderUnavailableError) as exc:
        await auth.get_current_principal(request_with(token()))

    assert exc.value.http_status == 503


def test_require_role_as_a_dependency(auth):
    app = FastAPI()
    require_admin = auth.require_role("admin")

    @app.exception_handler(ForbiddenError)
    async def forbidden(request, exc):
        return JSONResponse(status_code=exc.http_status, content={})

    @app.get("/admin")
    async def admin(principal=Depends(require_admin)):
        return {"sub": str(principal.sub)}

    def get(roles):
        return TestClient(app, cookies={"access_token": token(realm_access={"roles": roles})}).get("/admin")

    assert get(["admin"]).json() == {"sub": SUB}
    assert get(["user"]).status_code == 403
