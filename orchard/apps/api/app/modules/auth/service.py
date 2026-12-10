"""auth 模块业务：登录校验、续期轮换、登出吊销。业务判断都在这一层。

会话口径（决策 D2=B）：
- access token 无状态、短 TTL；refresh token 有状态、存 Redis 可吊销；
- 续期即轮换（旧 refresh 立即失效）；登出吊销当前 refresh。
"""

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.error_codes import AUTH_INVALID_CREDENTIALS, AUTH_TOKEN_INVALID, AUTH_USER_DISABLED
from app.core.exceptions import BizError
from app.core.session_store import SessionStore, new_refresh_token, rotate

from . import repo, security
from .schemas import AuthedUser, LoginIn, TokenOut, UserOut


@dataclass(frozen=True)
class LoginResult:
    """登录/续期结果：信封数据 + 需要写入 Cookie 的 refresh token。"""

    tokens: TokenOut
    refresh_token: str


def _issue(user: AuthedUser) -> tuple[str, int]:
    return security.create_access_token(user.id, user.username)


def _token_out(user: AuthedUser) -> TokenOut:
    access_token, expires_in = _issue(user)
    return TokenOut(
        access_token=access_token,
        expires_in=expires_in,
        user=UserOut.model_validate(user),
    )


async def login(session: AsyncSession, payload: LoginIn, store: SessionStore) -> LoginResult:
    """员工登录：校验密码与状态，签发 access + refresh 并记录最近登录时间。"""
    user = await repo.get_user_by_username(session, payload.username)
    if user is None or not security.verify_password(payload.password, user.password_hash):
        # 不区分"用户不存在/密码错误"，避免账号枚举
        raise BizError(AUTH_INVALID_CREDENTIALS, "用户名或密码错误")
    if user.status != 1:
        raise BizError(AUTH_USER_DISABLED, "账号已禁用，请联系管理员")

    authed = AuthedUser.from_orm_user(user)
    refresh_token = new_refresh_token()
    await store.save(
        refresh_token, authed.id, settings.refresh_token_expire_days * 86400
    )
    await repo.touch_last_login(session, user.id)
    return LoginResult(tokens=_token_out(authed), refresh_token=refresh_token)


async def refresh(session: AsyncSession, store: SessionStore, token: str | None) -> LoginResult:
    """续期：校验 refresh token → 轮换 → 发新 access。旧 token 立即失效。"""
    if not token:
        raise BizError(AUTH_TOKEN_INVALID, "未登录或会话缺失", http_status=401)
    user_id = await store.get(token)
    if user_id is None:
        raise BizError(AUTH_TOKEN_INVALID, "会话已失效，请重新登录", http_status=401)
    user = await repo.get_user_by_id(session, user_id)
    if user is None or user.status != 1:
        await store.revoke(token)
        raise BizError(AUTH_TOKEN_INVALID, "会话已失效，请重新登录", http_status=401)

    authed = AuthedUser.from_orm_user(user)
    new_token = await rotate(store, token, user.id)
    return LoginResult(tokens=_token_out(authed), refresh_token=new_token)


async def logout(store: SessionStore, token: str | None) -> None:
    """登出：吊销当前 refresh token（access token 短 TTL，自然过期）。"""
    if token:
        await store.revoke(token)


async def get_authed_user_by_token(session: AsyncSession, token: str) -> AuthedUser:
    """按 token 换当前用户快照；无效/用户不存在/已禁用统一 401。"""
    payload = security.decode_access_token(token)
    if payload is None:
        raise BizError(AUTH_TOKEN_INVALID, "令牌无效或已过期", http_status=401)
    user = await repo.get_user_by_id(session, str(payload["sub"]))
    if user is None:
        raise BizError(AUTH_TOKEN_INVALID, "令牌无效或已过期", http_status=401)
    if user.status != 1:
        raise BizError(AUTH_USER_DISABLED, "账号已禁用", http_status=401)
    return AuthedUser.from_orm_user(user)
