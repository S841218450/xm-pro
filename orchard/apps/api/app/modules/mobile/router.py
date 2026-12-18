"""mobile 路由：/mobile/home 今日页聚合（V1 首个 /mobile/* 接口）。"""

from fastapi import APIRouter

from app.core.response import Envelope, ok
from app.db.session import SessionDep
from app.modules.auth.deps import CurrentUser

from . import service
from .schemas import MobileHomeOut

router = APIRouter(prefix="/mobile", tags=["mobile"])


@router.get("/home", response_model=Envelope[MobileHomeOut], summary="今日页聚合")
async def get_mobile_home(
    session: SessionDep, user: CurrentUser
) -> Envelope[MobileHomeOut]:
    return ok(await service.get_home(session, user))


__all__ = ["router"]
