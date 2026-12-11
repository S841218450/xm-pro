from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """全局配置：环境变量同名覆盖，`.env` 作为本地开发默认值。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 应用
    app_name: str = "果园管理系统"
    app_version: str = "0.1.0"
    app_env: str = "dev"
    api_prefix: str = "/api"
    cors_origins: str = "http://localhost:5173,http://localhost:5174"

    # 数据库 / 缓存
    database_url: str = "postgresql+asyncpg://orchard:orchard@localhost:5432/orchard"
    redis_url: str = "redis://localhost:6379/0"

    # 日志
    log_level: str = "INFO"
    log_to_file: bool = False
    log_dir: str = "logs"

    # 请求链路
    request_id_header: str = "X-Request-Id"

    # 雪花 ID 序列模式：默认 inc=自增（时间严格有序）；
    # 会员/溯源码等防枚举场景在 .env 中覆盖为 rand，不进 .env.example
    snowflake_seq_mode: str = "inc"

    # 认证（员工 JWT）：生产必须改 JWT_SECRET
    # 密码散列固定 Argon2id（见 modules/auth/security.py），无强度旋钮可配
    jwt_secret: str = "dev-orchard-jwt-secret-change-me"
    jwt_algorithm: str = "HS256"
    # access token 短 TTL（前端静默续期）；refresh token 长 TTL 且可吊销
    access_token_expire_seconds: int = 30 * 60
    refresh_token_expire_days: int = 30
    # refresh cookie：子路径部署时 path=/orchard/api，域名就绪后 SESSION_COOKIE_SECURE=1
    session_cookie_name: str = "orchard_refresh"
    session_cookie_path: str = "/api"
    session_cookie_secure: bool = False
    session_key_prefix: str = "orchard:session:"
    # 幂等键：只缓存首次成功的 JSON 响应，默认 24 小时
    idempotency_key_prefix: str = "orchard:idem:"
    idempotency_ttl_seconds: int = 24 * 3600
    # 采集调度 tick 间隔（秒）：只决定扫描频率，是否入队由计划窗口决定
    scheduler_tick_seconds: int = 300
    # 采集数据保留天数：raw 原始行与失败快照超过该天数由 worker 清理任务删除
    collect_raw_retention_days: int = 90
    # 文件资产根目录（相对 apps/api；生产建议挂卷）
    asset_dir: str = "data/assets"

    @property
    def allowed_origins(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()