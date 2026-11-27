from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict:
    return {
        "success": True,
        "code": 0,
        "data": {
            "status": "ok",
            "version": settings.app_version,
            "env": settings.app_env,
        },
        "msg": "ok",
    }