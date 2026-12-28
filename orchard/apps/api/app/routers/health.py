from typing import Annotated

from fastapi import Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.responses import Response

from app.core.config import settings
from app.core.http.context import get_request_id
from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router
from app.core.redis import ping_redis
from app.db.probe import ping_db
from app.db.session import SessionDep

router = make_router(tags=["health"])


class HealthData(BaseModel):
    status: str = "ok"
    version: str
    env: str
    request_id: str


class ReadyData(BaseModel):
    """就绪详情：分别给出数据库与 Redis 的可用性，便于 compose/运维定位。"""

    status: str
    database: bool
    redis: bool


async def redis_ready() -> bool:
    """Redis 探活（可被测试 override）。"""
    return await ping_redis()


@router.get("/health", response_model=Envelope[HealthData], summary="健康检查")
async def health() -> Envelope[HealthData]:
    """进程存活探针：不查数据库/Redis，仅确认应用可响应。"""
    return ok(
        HealthData(
            version=settings.app_version,
            env=settings.app_env,
            request_id=get_request_id(),
        )
    )


@router.get("/health/ready", response_model=Envelope[ReadyData], summary="就绪检查")
async def ready(
    session: SessionDep, redis_ok: Annotated[bool, Depends(redis_ready)]
) -> Response:
    """依赖探针：数据库与 Redis 都通才 200，否则 503（供 compose healthcheck）。

    不用 response_model 直接返回 Envelope，是因为失败态需要 503 状态码；
    OpenAPI 仍按声明生成 schema。
    """
    db_ok = await ping_db(session)

    ok_all = db_ok and redis_ok
    body = Envelope[ReadyData](
        success=ok_all,
        data=ReadyData(
            status="ok" if ok_all else "degraded", database=db_ok, redis=redis_ok
        ),
        msg="ok" if ok_all else "依赖不可用",
    )
    return JSONResponse(status_code=200 if ok_all else 503, content=body.model_dump())
