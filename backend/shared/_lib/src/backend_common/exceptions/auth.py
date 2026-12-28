from backend_common.exceptions.base import BaseError


class UnauthorizedError(BaseError):
    def __init__(self, *, detail: str | None = None, cause: Exception | None = None) -> None:
        super().__init__(
            message="Missing or invalid token",
            code="UNAUTHORIZED",
            context={"detail": detail} if detail else {},
            cause=cause,
            http_status=401,
        )


class ForbiddenError(BaseError):
    def __init__(self) -> None:
        super().__init__(
            message="Insufficient permissions",
            code="FORBIDDEN",
            http_status=403,
        )


class IdentityProviderUnavailableError(BaseError):
    def __init__(self, detail: str | None = None, *, cause: Exception | None = None) -> None:
        super().__init__(
            message="Identity provider unavailable",
            code="IDENTITY_PROVIDER_UNAVAILABLE",
            context={"detail": detail},
            cause=cause,
            http_status=503,
        )
