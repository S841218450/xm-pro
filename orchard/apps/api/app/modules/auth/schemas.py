"""auth 模块出入参模型与请求内用户快照。"""

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.permissions import ALL_PERMISSIONS

from .models import SysUser


class LoginIn(BaseModel):
    username: str = Field(min_length=3, max_length=64, description="登录名")
    password: str = Field(min_length=6, max_length=128, description="密码")


class AuthedUser(BaseModel):
    """请求内当前员工快照：权限码由角色装配，请求内不再回库。"""

    model_config = ConfigDict(frozen=True)

    id: str
    username: str
    name: str
    phone: str | None = None
    status: int = 1
    role_id: str
    role_code: str
    role_name: str
    permissions: frozenset[str]

    def has(self, permission: str) -> bool:
        return ALL_PERMISSIONS in self.permissions or permission in self.permissions

    @model_validator(mode="after")
    def _check_role_fields(self) -> "AuthedUser":
        if not self.role_code:
            raise ValueError("role_code 不能为空")
        return self

    @classmethod
    def from_orm_user(cls, user: SysUser) -> "AuthedUser":
        """SysUser（role 必须已加载）→ 请求内快照。"""
        role = user.role
        return cls(
            id=user.id,
            username=user.username,
            name=user.name,
            phone=user.phone,
            status=user.status,
            role_id=role.id,
            role_code=role.code,
            role_name=role.name,
            permissions=frozenset(role.permissions or []),
        )


class UserOut(BaseModel):
    """对外员工视图（登录响应与 /me 共用）。"""

    id: str
    username: str
    name: str
    phone: str | None = None
    role_id: str
    role_code: str
    role_name: str
    permissions: list[str]
    status: int

    model_config = ConfigDict(from_attributes=True)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut
