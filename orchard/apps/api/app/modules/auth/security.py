"""认证安全原语：Argon2id 密码散列 + JWT 签发/校验。

仅 auth 模块内部使用；其他模块经 deps.get_current_user / require_permission 消费，
不要绕过这里直接操作令牌或散列。

Argon2id 参数固定取 argon2-cffi 库默认值（memory_cost=64MB、time_cost=3、
parallelism=4，OWASP 推荐档位），不提供配置旋钮；测试经替换 `_hasher` 降本加速。
"""

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import settings

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """明文密码 → Argon2id 散列（argon2-cffi 默认参数）。"""
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """校验密码；散列格式异常/不匹配一律按校验失败处理，不抛错。"""
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def create_access_token(user_id: str, username: str, farm_id: str | None = None) -> tuple[str, int]:
    """签发员工 access token，返回 (token, 有效期秒数)。

    farm_id 写入载荷供端侧读取果园归属（H5-0）；范围判定仍以库内快照为准。
    """
    expires_in = settings.access_token_expire_seconds
    now = datetime.now(UTC)
    payload = {
        "sub": user_id,
        "username": username,
        "iat": int(now.timestamp()),
        "exp": now + timedelta(seconds=expires_in),
    }
    if farm_id is not None:
        payload["farm_id"] = farm_id
    token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, expires_in


def decode_access_token(token: str) -> dict[str, Any] | None:
    """校验并解码 token；无效/过期/缺 sub 返回 None（不区分原因，避免泄露细节）。"""
    try:
        payload: dict[str, Any] = jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
    except jwt.PyJWTError:
        return None
    if not payload.get("sub"):
        return None
    return payload
