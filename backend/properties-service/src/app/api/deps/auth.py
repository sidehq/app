from fastapi import Request

from app.core.config.settings import settings
from backend_common.auth.jwt_auth import JwtAuth
from backend_common.auth.principal import Principal

auth = JwtAuth(
    jwks_url=settings.KC_JWKS_URL,
    issuer=settings.KC_ISSUER,
    audience=settings.OIDC_AUDIENCE,
)

get_current_principal = auth.get_current_principal
require_admin = auth.require_role(settings.ADMIN_ROLE)


async def get_current_principal_optional(request: Request) -> Principal | None:
    token = request.cookies.get("access_token")
    if not token:
        return None
    try:
        return await get_current_principal(request)
    except Exception:
        return None
