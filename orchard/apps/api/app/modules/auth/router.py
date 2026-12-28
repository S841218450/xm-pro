"""auth 模块路由：员工登录、续期、当前用户、登出。

路径前缀 /api/admin/auth/*；会话口径（D2=B）：
- access token 走 Authorization 头，短 TTL；
- refresh token 走 HttpOnly Cookie，续期即轮换，登出吊销。
"""

from typing import Annotated

from fastapi import Depends, Request, Response

from app.core.config import settings
from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router
from app.core.session_store import SessionStore, get_session_store
from app.db.session import SessionDep

from . import service
from .deps import CurrentUser
from .schemas import LoginIn, TokenOut, UserOut
from .stores import (
    LoginThrottleStore,
    UserCacheStore,
    get_login_throttle,
    get_user_cache,
)

router = make_router(prefix="/admin/auth", tags=["auth"])

StoreDep = Annotated[SessionStore, Depends(get_session_store)]
ThrottleDep = Annotated[LoginThrottleStore, Depends(get_login_throttle)]
CacheDep = Annotated[UserCacheStore, Depends(get_user_cache)]


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.refresh_token_expire_days * 86400,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        path=settings.session_cookie_path,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(key=settings.session_cookie_name, path=settings.session_cookie_path)


@router.post("/login", response_model=Envelope[TokenOut], summary="员工登录")
async def login(
    payload: LoginIn,
    session: SessionDep,
    store: StoreDep,
    throttle: ThrottleDep,
    cache: CacheDep,
    response: Response,
) -> Envelope[TokenOut]:
    """账号密码换 access token，refresh token 写入 HttpOnly Cookie。

    失败返回 1101/1104/1105 业务码（HTTP 200 信封，锁定时 429）。
    """
    result = await service.login(session, payload, store, throttle, cache)
    _set_refresh_cookie(response, result.refresh_token)
    return ok(result.tokens)


@router.post("/refresh", response_model=Envelope[TokenOut], summary="续期（轮换）")
async def refresh(
    request: Request, session: SessionDep, store: StoreDep, cache: CacheDep, response: Response
) -> Envelope[TokenOut]:
    """用 Cookie 里的 refresh token 换新 access token，并轮换 refresh。"""
    token = request.cookies.get(settings.session_cookie_name)
    result = await service.refresh(session, store, token, cache)
    _set_refresh_cookie(response, result.refresh_token)
    return ok(result.tokens)


@router.get("/me", response_model=Envelope[UserOut], summary="当前登录员工")
async def me(user: CurrentUser) -> Envelope[UserOut]:
    """返回当前 token 对应员工与权限码集合（前端据此渲染菜单/按钮）。"""
    return ok(UserOut.model_validate(user))


@router.post("/logout", response_model=Envelope[None], summary="登出")
async def logout(request: Request, store: StoreDep, response: Response) -> Envelope[None]:
    """吊销 refresh token 并清 Cookie；access token 短 TTL 自然过期。"""
    await service.logout(store, request.cookies.get(settings.session_cookie_name))
    _clear_refresh_cookie(response)
    return ok(None, msg="已登出")
