from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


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
    # uvicorn 启动参数需与之一致：--host {api_host} --port {api_port}；仅用于启动横幅展示
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://localhost:5174"

    # 数据库 / 缓存：连接串由 PG_* 变量拼装（见 database_url 属性），不单独配 URL
    pg_host: str = "localhost"
    pg_port: int = 5432
    pg_user: str = "orchard"
    pg_password: str = "orchard"
    pg_db: str = "orchard"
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
    # 会话按 user 索引：全端下线用（决策 2026-12-14 §2.6）
    user_sessions_key_prefix: str = "orchard:user_sessions:"
    # 登录失败限流计数键（决策 2026-12-14 §2.2）
    login_throttle_key_prefix: str = "orchard:login:fail:"
    # 幂等键：只缓存首次成功的 JSON 响应，默认 24 小时
    idempotency_key_prefix: str = "orchard:idem:"
    idempotency_ttl_seconds: int = 24 * 3600
    # 用户快照缓存：TTL 与 access token 一致，禁用/改角色须主动失效（决策 2026-12-14 §2.1）
    user_cache_key_prefix: str = "orchard:user:"
    user_cache_ttl_seconds: int = 30 * 60
    # 接口限流：固定窗口按 IP 计数，豁免 /api/health*（决策 2026-12-14 §2.3）
    rate_limit_enabled: bool = True
    rate_limit_per_minute: int = 600
    rate_limit_key_prefix: str = "orchard:ratelimit:"
    # 采集调度 tick 间隔（秒）：只决定扫描频率，是否入队由计划窗口决定
    scheduler_tick_seconds: int = 300
    # 采集数据保留天数：raw 原始行与失败快照超过该天数由 worker 清理任务删除
    collect_raw_retention_days: int = 90
    # 文件资产根目录（相对 apps/api；生产建议挂卷）
    asset_dir: str = "data/assets"
    # 采集凭证：按采集器隔离的加密 cookie 文件目录 + Fernet 密钥（密钥只走 env）
    collect_cookie_dir: str = "data/secrets/cookies"
    collect_cookie_key: str = ""
    # 公共媒体存储：local 本地卷（默认）/ cos 腾讯云私有桶
    storage_backend: str = "local"
    # 临时媒体保留小时数：上传未绑定即过期，由清理任务删除
    media_temp_ttl_hours: int = 24
    # 媒体访问签名有效期（秒）：本地 raw 与 COS 预签名共用，建议 10–30 分钟
    media_url_ttl_seconds: int = 900
    # 本地 raw URL HMAC 密钥；留空回退 JWT_SECRET（仅内部签名，不影响登录令牌）
    media_signing_secret: str = ""
    # 清理任务单批条数（避免一次拉满内存）
    media_cleanup_batch: int = 200
    # 腾讯云 COS（仅 storage_backend=cos 时使用；密钥只进 env）
    cos_region: str = ""
    cos_bucket: str = ""
    cos_secret_id: str = ""
    cos_secret_key: str = ""

    @property
    def allowed_origins(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def database_url(self) -> str:
        """由 PG_* 变量拼装连接串；URL.create 自动转义密码中的特殊字符。"""
        return URL.create(
            "postgresql+asyncpg",
            username=self.pg_user,
            password=self.pg_password,
            host=self.pg_host,
            port=self.pg_port,
            database=self.pg_db,
        ).render_as_string(hide_password=False)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()