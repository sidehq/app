import os


class Settings:
    FRONT_BASE_URL: str
    CACHE_REACTIVATION_TTL_SECONDS: int
    ADMIN_ROLE: str
    CORS_ORIGINS: list[str]
    COOKIE_SECURE: bool

    def __init__(self) -> None:
        self.FRONT_BASE_URL = os.getenv("FRONT_BASE_URL")
        if not self.FRONT_BASE_URL:
            raise RuntimeError("FRONT_BASE_URL is not set")

        self.CACHE_REACTIVATION_TTL_SECONDS = int(
            os.getenv("CACHE_REACTIVATION_TTL_SECONDS", "900")
        )

        self.ADMIN_ROLE = os.getenv("ADMIN_ROLE", "admin")

        # Comma-separated; unset keeps the local dev origins.
        cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:8080,http://127.0.0.1:8080")
        self.CORS_ORIGINS = [origin.strip() for origin in cors_origins.split(",") if origin.strip()]

        self.COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"


settings = Settings()