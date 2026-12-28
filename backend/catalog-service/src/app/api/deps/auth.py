from app.core.config.settings import settings
from backend_common.auth.jwt_auth import JwtAuth

auth = JwtAuth(
    jwks_url=settings.KC_JWKS_URL,
    issuer=settings.KC_ISSUER,
    audience=settings.OIDC_AUDIENCE,
)

get_current_principal = auth.get_current_principal
require_admin = auth.require_role(settings.ADMIN_ROLE)
