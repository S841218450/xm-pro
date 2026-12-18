"""production 路由共享依赖：权限别名 + 会话。"""

from typing import Annotated

from fastapi import Depends

from app.core.permissions import PRODUCTION_READ, PRODUCTION_WRITE
from app.db.session import SessionDep
from app.modules.auth.deps import AuthedUser, require_permission

CanRead = Annotated[AuthedUser, Depends(require_permission(PRODUCTION_READ))]
CanWrite = Annotated[AuthedUser, Depends(require_permission(PRODUCTION_WRITE))]

__all__ = ["CanRead", "CanWrite", "SessionDep"]
