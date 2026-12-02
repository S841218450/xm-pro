"""auth 模块业务：登录校验、token 换用户。业务判断都在这一层。"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.error_codes import AUTH_INVALID_CREDENTIALS, AUTH_TOKEN_INVALID, AUTH_USER_DISABLED
from app.core.exceptions import BizError

from . import repo, security
from .schemas import AuthedUser, LoginIn, TokenOut, UserOut


async def login(session: AsyncSession, payload: LoginIn) -> TokenOut:
    """员工登录：校验密码与状态，签发 token 并记录最近登录时间。"""
    user = await repo.get_user_by_username(session, payload.username)
    if user is None or not security.verify_password(payload.password, user.password_hash):
        # 不区分"用户不存在/密码错误"，避免账号枚举
        raise BizError(AUTH_INVALID_CREDENTIALS, "用户名或密码错误")
    if user.status != 1:
        raise BizError(AUTH_USER_DISABLED, "账号已禁用，请联系管理员")

    token, expires_in = security.create_access_token(user.id, user.username)
    await repo.touch_last_login(session, user.id)
    authed = AuthedUser.from_orm_user(user)
    return TokenOut(
        access_token=token,
        expires_in=expires_in,
        user=UserOut.model_validate(authed),
    )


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
