"""auth 模块 ORM：角色与员工账号。

- role：角色与 `module:action` 权限码集合（JSONB 数组，"*" 为超管通配）；
- sys_user：后台登录账号。employee_id/farm_id 关联 masterdata 的员工档案与果园
  （H5-0 数据范围：登录态由此携带果园归属；全局账号两者为空 = 不限果园）。
"""

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.snowflake import SnowflakeModule
from app.db.base import Base, IdTimestampMixin

# JSONB 在 PostgreSQL 上生效，SQLite（测试）退化为 JSON，两边行为一致
JSON_VARIANT = JSON().with_variant(JSONB(), "postgresql")


class Role(Base, IdTimestampMixin):
    """角色：权限码集合 + 是否内置（内置角色不可删除）。"""

    __tablename__ = "role"
    __snowflake_module__ = SnowflakeModule.ROLE

    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(64))
    permissions: Mapped[list[str]] = mapped_column(JSON_VARIANT, nullable=False, default=list)
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=False)
    remark: Mapped[str | None] = mapped_column(String(255))


class SysUser(Base, IdTimestampMixin):
    """员工登录账号：一个账号一个角色（首版简化），状态 1=启用 0=禁用。"""

    __tablename__ = "sys_user"
    __snowflake_module__ = SnowflakeModule.SYS_USER

    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(String(128))
    name: Mapped[str] = mapped_column(String(64))
    phone: Mapped[str | None] = mapped_column(String(20))
    employee_id: Mapped[str | None] = mapped_column(ForeignKey("employee.id"), index=True)
    farm_id: Mapped[str | None] = mapped_column(ForeignKey("farm.id"), index=True)
    role_id: Mapped[str] = mapped_column(ForeignKey("role.id"), index=True)
    status: Mapped[int] = mapped_column(Integer, default=1)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    role: Mapped[Role] = relationship()  # 查询侧统一经 repo selectinload，禁止懒加载
