"""auth 依赖：当前用户解析与 RBAC 权限校验。

用法（业务路由声明式挂权限）：
    from app.modules.auth.deps import AuthedUser, require_permission

    @router.get("/farms", response_model=Envelope[PageData[FarmOut]])
    async def list_farms(
        user: Annotated[AuthedUser, Depends(require_permission(Perm.MASTERDATA_READ))],
    ) -> ...

权限语义：`"*"` 为超管通配放行，否则必须精确命中权限码；
未登录/令牌失效统一 HTTP 401，权限不足 HTTP 403，均走统一信封。
"""

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer

from app.core.http.error_codes import AUTH_FORBIDDEN, AUTH_TOKEN_INVALID
from app.core.http.exceptions import BizError
from app.db.session import SessionDep

from . import service
from .schemas import AuthedUser as AuthedUser
from .stores import UserCacheStore, get_user_cache

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/admin/auth/login", auto_error=False)

TokenDep = Annotated[str | None, Depends(oauth2_scheme)]
UserCacheDep = Annotated[UserCacheStore, Depends(get_user_cache)]


async def get_current_user(token: TokenDep, session: SessionDep, cache: UserCacheDep) -> AuthedUser:
    """从 Bearer token 解析当前员工；缺令牌/失效/禁用统一 1102/1104（HTTP 401）。

    先查用户快照缓存，miss 才回源 PG（决策 2026-12-14 §2.1）。
    """
    if not token:
        raise BizError(AUTH_TOKEN_INVALID, "未登录或令牌缺失", http_status=401)
    return await service.get_authed_user_by_token(session, token, cache)


CurrentUser = Annotated[AuthedUser, Depends(get_current_user)]


def require_permission(permission: str) -> Callable[[AuthedUser], Awaitable[AuthedUser]]:
    """按权限码校验当前用户，未命中抛 1103（HTTP 403）。"""

    async def checker(user: CurrentUser) -> AuthedUser:
        if not user.has(permission):
            raise BizError(AUTH_FORBIDDEN, f"无权限：{permission}", http_status=403)
        return user

    return checker
