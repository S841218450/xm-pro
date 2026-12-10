"""masterdata 路由共享的依赖别名（权限 + 会话）。"""

from typing import Annotated

from fastapi import Depends

from app.core.permissions import MASTERDATA_READ, MASTERDATA_WRITE
from app.db.session import SessionDep
from app.modules.auth.deps import AuthedUser, require_permission

CanRead = Annotated[AuthedUser, Depends(require_permission(MASTERDATA_READ))]
CanWrite = Annotated[AuthedUser, Depends(require_permission(MASTERDATA_WRITE))]

__all__ = ["CanRead", "CanWrite", "SessionDep"]
