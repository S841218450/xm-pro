"""采集路由共享依赖：权限别名 + 冷却存储。"""

from typing import Annotated

from fastapi import Depends

from app.core.permissions import DECISION_READ, DECISION_WRITE
from app.db.session import SessionDep
from app.modules.auth.deps import AuthedUser, require_permission
from app.modules.decision.cooldown import CooldownStore, get_cooldown_store

CanRead = Annotated[AuthedUser, Depends(require_permission(DECISION_READ))]
CanWrite = Annotated[AuthedUser, Depends(require_permission(DECISION_WRITE))]
CooldownDep = Annotated[CooldownStore, Depends(get_cooldown_store)]

__all__ = ["CanRead", "CanWrite", "CooldownDep", "SessionDep"]
