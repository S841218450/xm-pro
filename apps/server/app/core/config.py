"""应用配置。密钥一律经环境变量/infra/.env 注入，不进仓库。"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "production"
    # 路径前缀见 docs/方案/2026-12-08-B0-Monorepo初始化与部署方案.md（nginx 剥离 /xorchard/api）
    database_url: str = "postgresql+asyncpg://xm_pro:xm_pro@localhost:5432/xm_pro"
    redis_url: str = "redis://:password@localhost:6379/3"
    # Redis 键统一前缀（共享实例防冲突双保险之一，另一保险是独立 db index）
    redis_key_prefix: str = "xmpro:"
    session_ttl_days: int = 30
    # HTTP 阶段（无域名 IP 直访）Secure=false；域名切 HTTPS 时改 true
    cookie_secure: bool = False
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
