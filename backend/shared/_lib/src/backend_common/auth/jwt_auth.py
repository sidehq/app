import uuid
from collections.abc import Awaitable, Callable
from functools import partial

import jwt
from fastapi import Depends, Request
from fastapi.concurrency import run_in_threadpool
from jwt import PyJWKClient, PyJWKClientConnectionError, PyJWKClientError
from jwt.exceptions import (
    DecodeError,
    ExpiredSignatureError,
    InvalidAudienceError,
    InvalidIssuerError,
    InvalidSignatureError,
    InvalidTokenError,
)

from backend_common.auth.principal import Principal
from backend_common.exceptions.auth import (
    ForbiddenError,
    IdentityProviderUnavailableError,
    UnauthorizedError,
)
from backend_common.logging.context import user_id_ctx


class JwtAuth:
    """Validates the `access_token` cookie against the identity provider's JWKS."""

    def __init__(self, *, jwks_url: str, issuer: str, audience: str) -> None:
        self._jwks_client = PyJWKClient(jwks_url)
        self._issuer = issuer
        self._audience = audience

    async def get_current_principal(self, request: Request) -> Principal:
        principal = getattr(request.state, "principal", None)
        if principal is not None:
            return principal

        token = request.cookies.get("access_token")
        if not token:
            raise UnauthorizedError(detail="Missing access_token cookie")

        principal = _principal_from(await self._decode(token))
        request.state.principal = principal
        user_id_ctx.set(str(principal.sub))
        return principal

    def require_role(self, role: str) -> Callable[..., Awaitable[Principal]]:
        async def require(principal: Principal = Depends(self.get_current_principal)) -> Principal:
            if role not in principal.roles:
                raise ForbiddenError()
            return principal

        return require

    async def _decode(self, token: str) -> dict:
        try:
            signing_key = await run_in_threadpool(self._jwks_client.get_signing_key_from_jwt, token)
        except PyJWKClientConnectionError as exc:
            # Not a 401: the token may be fine, and the front would log the user out.
            raise IdentityProviderUnavailableError("Could not reach JWKS endpoint", cause=exc) from exc
        except PyJWKClientError as exc:
            raise UnauthorizedError(cause=exc) from exc
        except InvalidTokenError as exc:  # a malformed token fails while reading its `kid`
            raise UnauthorizedError(detail="Malformed token", cause=exc) from exc

        try:
            return await run_in_threadpool(
                partial(
                    jwt.decode,
                    token,
                    signing_key.key,
                    algorithms=["RS256"],
                    audience=self._audience,
                    issuer=self._issuer,
                )
            )
        except ExpiredSignatureError as exc:
            raise UnauthorizedError(detail="Token expired", cause=exc) from exc
        except (InvalidAudienceError, InvalidIssuerError) as exc:
            raise UnauthorizedError(detail="Invalid token claims", cause=exc) from exc
        except (InvalidSignatureError, DecodeError) as exc:
            raise UnauthorizedError(detail="Invalid token signature", cause=exc) from exc
        except InvalidTokenError as exc:
            raise UnauthorizedError(cause=exc) from exc


def _principal_from(claims: dict) -> Principal:
    sub_raw = claims.get("sub")
    if not sub_raw:
        raise UnauthorizedError(detail="Missing sub claim")

    try:
        sub = uuid.UUID(str(sub_raw))
    except ValueError as exc:
        raise UnauthorizedError(detail="Invalid sub claim", cause=exc) from exc

    return Principal(
        sub=sub,
        email=claims.get("email"),
        email_verified=bool(claims.get("email_verified", False)),
        roles=claims.get("realm_access", {}).get("roles", []),
    )
