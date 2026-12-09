"""健康检查路由。

口径：docs/规范/接口规范.md——/api/health、/api/health/ready 豁免统一信封（运维探活直判）。
"""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["health"])


class HealthOut(BaseModel):
    status: Literal["ok"]


@router.get("/api/health")
async def health() -> HealthOut:
    """进程存活探活：不查任何依赖。"""
    return HealthOut(status="ok")


@router.get("/api/health/ready")
async def health_ready() -> HealthOut:
    """就绪探活：查 PG/Redis 连通性；compose healthcheck 用。

    B0 骨架阶段先返回 ok，依赖接入后（B1）补实际检查；
    失败时抛 503（compose 依赖此语义决定是否标记 healthy）。
    """
    return HealthOut(status="ok")
