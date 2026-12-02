"""auth 模块路由：员工登录、当前用户、登出。

路径前缀 /api/admin/auth/*；信封约定与错误码注册表见 core。
"""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.response import Envelope, ok
from app.db.session import get_session

from . import service
from .deps import CurrentUser
from .schemas import LoginIn, TokenOut, UserOut

router = APIRouter(prefix="/admin/auth", tags=["auth"])


@router.post("/login", response_model=Envelope[TokenOut], summary="员工登录")
async def login(
    payload: LoginIn, session: Annotated[AsyncSession, Depends(get_session)]
) -> Envelope[TokenOut]:
    """账号密码换 JWT；失败返回 1101/1104 业务码（HTTP 200 信封）。"""
    return ok(await service.login(session, payload))


@router.get("/me", response_model=Envelope[UserOut], summary="当前登录员工")
async def me(user: CurrentUser) -> Envelope[UserOut]:
    """返回当前 token 对应员工与权限码集合（前端据此渲染菜单/按钮）。"""
    return ok(UserOut.model_validate(user))


@router.post("/logout", response_model=Envelope[None], summary="登出")
async def logout() -> Envelope[None]:
    """JWT 无状态登出：客户端丢弃令牌即可；服务端吊销待 Redis 会话接入后实现。"""
    return ok(None, msg="已登出")
