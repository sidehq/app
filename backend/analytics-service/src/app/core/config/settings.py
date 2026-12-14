from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_ANALYTICS_URL: str = ""
    REDIS_URL: str = ""

    KC_JWKS_URL: str = ""
    KC_ISSUER: str = ""
    OIDC_AUDIENCE: str = ""

    # Comma-separated; unset keeps the local dev origins.
    CORS_ORIGINS: str = "http://localhost:8080,http://127.0.0.1:8080"

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    class Config:
        env_file = ".env"


settings = Settings()
