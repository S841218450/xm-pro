"""auth 模块出入参模型、请求内用户快照与数据范围判定。

数据范围（H5-0）口径（docs/模块/移动端/03-数据范围与账号-执行计划.md §1，唯一事实源）：
- 范围由后端 service 注入，不接受前端传参放宽；前端隐藏不作安全手段；
- 家人之间只按 farm_id（果园）切，不按人切，家人可见本果园全部；
- farm_id 为空 = 全局账号（超管/PC 管理侧），不做果园过滤，行为与历史一致；
- 越权统一 SCOPE_NOT_FOUND(1106)，语义「不存在或不属于当前用户/果园」，
  对范围账号而言"查不到"与"不是你的"不可区分，不泄露存在性；
- 雇工预留：接口层预留「本人任务」过滤位（按 employee 过滤任务），家人场景
  不生效；启用雇工需新决策，启用后在列表 service 叠加 employee 过滤，契约不变。
"""

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.http.error_codes import SCOPE_NOT_FOUND
from app.core.http.exceptions import BizError
from app.core.permissions import ALL_PERMISSIONS

from .models import SysUser


class LoginIn(BaseModel):
    username: str = Field(min_length=3, max_length=64, description="登录名")
    password: str = Field(min_length=6, max_length=128, description="密码")


class AuthedUser(BaseModel):
    """请求内当前员工快照：权限码由角色装配，请求内不再回库。

    farm_id/employee_id 携带果园归属（H5-0）：空 = 全局账号不限果园；
    范围判定统一走下方 scope 助手，不要在业务层直接比较。
    """

    model_config = ConfigDict(frozen=True)

    id: str
    username: str
    name: str
    phone: str | None = None
    status: int = 1
    employee_id: str | None = None
    farm_id: str | None = None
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
            employee_id=user.employee_id,
            farm_id=user.farm_id,
            role_id=role.id,
            role_code=role.code,
            role_name=role.name,
            permissions=frozenset(role.permissions or []),
        )


def scoped_farm_id(user: AuthedUser) -> str | None:
    """列表注入的果园过滤值；None = 全局账号不过滤（调用方不得自行放宽）。"""
    return user.farm_id


def in_farm_scope(user: AuthedUser, resource_farm_id: str | None) -> bool:
    """资源是否落在当前账号范围内；全局账号恒在范围内。"""
    return user.farm_id is None or resource_farm_id == user.farm_id


def ensure_farm_scope(user: AuthedUser, resource_farm_id: str | None) -> None:
    """写/读入口归属校验：范围账号访问他 farm 资源一律按不存在处理（1106）。"""
    if not in_farm_scope(user, resource_farm_id):
        raise BizError(SCOPE_NOT_FOUND, "资源不存在或不属于当前果园")


class UserOut(BaseModel):
    """对外员工视图（登录响应与 /me 共用）。"""

    id: str
    username: str
    name: str
    phone: str | None = None
    employee_id: str | None = None
    farm_id: str | None = None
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
