from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import settings
from app.core.context import get_request_id
from app.core.response import Envelope, ok

router = APIRouter(tags=["health"])


class HealthData(BaseModel):
    status: str = "ok"
    version: str
    env: str
    request_id: str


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