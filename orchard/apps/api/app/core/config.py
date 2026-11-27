from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "果园管理系统"
    app_version: str = "0.1.0"
    app_env: str = "dev"
    api_prefix: str = "/api"
    cors_origins: str = "http://localhost:5173,http://localhost:5174"

    database_url: str = "postgresql+asyncpg://orchard:orchard@localhost:5432/orchard"
    redis_url: str = "redis://localhost:6379/0"

    @property
    def allowed_origins(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()