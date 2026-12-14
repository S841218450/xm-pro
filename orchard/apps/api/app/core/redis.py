"""Redis 客户端：进程内惰性单例。

用途：缓存、会话、限流、队列（ARQ）；API 与 worker 各自持有自己的连接池。
约定：Redis 不存唯一业务状态，可重建（数据库规范 §6）。
"""

from redis.asyncio import Redis

from app.core.config import settings

_client: Redis | None = None


def get_redis() -> Redis:
    """取当前进程的 Redis 客户端（首次调用时建连接池）。

    带连接/读写超时与健康检查间隔：Redis 抖动时快速失败，不挂起请求
    （决策 2026-12-14 §2.7）。
    """
    global _client
    if _client is None:
        _client = Redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=3,
            socket_timeout=5,
            health_check_interval=30,
        )
    return _client


async def ping_redis() -> bool:
    """探活：PING 成功为 True；失败不抛错（探针需要用布尔判断）。"""
    try:
        return bool(await get_redis().ping())
    except Exception:
        return False


async def close_redis() -> None:
    """进程退出时释放连接池。"""
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None
