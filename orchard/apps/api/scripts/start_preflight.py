"""start.sh 的启动前自检：配置红线 + PostgreSQL/Redis 可达性（只读，不改库）。

退出码 0 通过、1 不通过（start.sh 会中止）；警告不阻塞启动。
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.config import settings  # noqa: E402

DEFAULT_JWT_SECRET = "dev-orchard-jwt-secret-change-me"


def check_config() -> tuple[list[str], list[str]]:
    """返回 (errors, warnings)：生产密钥红线与存储配置完整性。"""
    errors: list[str] = []
    warns: list[str] = []
    if settings.app_env == "production":
        if settings.jwt_secret == DEFAULT_JWT_SECRET or len(settings.jwt_secret) < 32:
            errors.append(
                "APP_ENV=production 时 JWT_SECRET 必须是至少 32 位的随机串（当前为默认值或过短）"
            )
        if not settings.session_cookie_secure:
            warns.append("APP_ENV=production 但 SESSION_COOKIE_SECURE=false，HTTPS 部署应打开")
    elif settings.jwt_secret == DEFAULT_JWT_SECRET:
        warns.append("正在使用开发默认 JWT_SECRET，仅限本地；生产必须替换")
    if settings.storage_backend not in {"local", "cos"}:
        errors.append(f"STORAGE_BACKEND={settings.storage_backend!r} 不支持（local / cos）")
    if settings.storage_backend == "cos":
        missing = [
            name
            for name, value in {
                "COS_REGION": settings.cos_region,
                "COS_BUCKET": settings.cos_bucket,
                "COS_SECRET_ID": settings.cos_secret_id,
                "COS_SECRET_KEY": settings.cos_secret_key,
            }.items()
            if not value
        ]
        if missing:
            errors.append("STORAGE_BACKEND=cos 但缺少：" + "、".join(missing))
    return errors, warns


def _scrub(detail: str) -> str:
    """错误文案脱敏：不把密码/密钥带进终端。"""
    for secret in (settings.pg_password, settings.jwt_secret):
        if secret:
            detail = detail.replace(secret, "***")
    return " ".join(detail.split())[:160]


async def _ping_db() -> str | None:
    """PostgreSQL 连通性探活；失败返回脱敏原因。"""
    engine = create_async_engine(settings.database_url, connect_args={"timeout": 5})
    try:
        async with asyncio.timeout(8):
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
        return None
    except Exception as exc:  # noqa: BLE001 - 自检要把任意连接错误收成一行原因
        return _scrub(f"{type(exc).__name__}: {exc}")
    finally:
        await engine.dispose()


async def _ping_redis() -> str | None:
    """Redis 连通性探活；失败返回脱敏原因。"""
    client = Redis.from_url(
        settings.redis_url,
        decode_responses=True,
        socket_connect_timeout=3,
        socket_timeout=3,
    )
    try:
        async with asyncio.timeout(6):
            await client.ping()
        return None
    except Exception as exc:  # noqa: BLE001 - 同上
        return _scrub(f"{type(exc).__name__}: {exc}")
    finally:
        await client.aclose()


def main() -> int:
    """打印自检结论；有错误返回 1，只有警告返回 0。"""
    errors, warns = check_config()
    for item in warns:
        print(f"[warn] {item}")
    for item in errors:
        print(f"[fail] {item}")
    if errors:
        print("配置自检未通过")
        return 1

    db_error = asyncio.run(_ping_db())
    redis_error = asyncio.run(_ping_redis())
    if db_error:
        print(f"[fail] PostgreSQL 不可达：{db_error}")
        print("  检查 .env 的 PG_HOST / PG_PORT / PG_USER / PG_PASSWORD / PG_DB")
    else:
        print(
            f"[ok] PostgreSQL {settings.pg_user}@{settings.pg_host}:"
            f"{settings.pg_port}/{settings.pg_db} 可连接"
        )
    if redis_error:
        print(f"[fail] Redis 不可达：{redis_error}")
        print("  检查 .env 的 REDIS_URL，或确认本机 Redis 已启动")
    else:
        print("[ok] Redis 可连接")
    if db_error or redis_error:
        print("环境自检未通过")
        return 1
    print(f"[ok] 环境自检通过（APP_ENV={settings.app_env}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
